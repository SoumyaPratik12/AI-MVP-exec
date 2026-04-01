"""services/feedback.py — Outcome-quality feedback loop: score adjustment, learning weights, connector reliability."""
from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from db.models import ConnectorState, IngestedSignal, LearningWeight, OutcomeFeedback, Recommendation

logger = logging.getLogger(__name__)

_FEEDBACK_WEIGHT = 0.15


def record_feedback(
    db: Session,
    *,
    recommendation_id: int,
    initiative_id: int | None,
    run_id: int | None,
    outcome_quality: float,
    kpi_achieved: bool | None,
    actual_effort: str | None,
    notes: str,
    recorded_by: str,
) -> OutcomeFeedback:
    outcome_quality = max(0.0, min(1.0, outcome_quality))
    feedback = OutcomeFeedback(
        recommendation_id=recommendation_id,
        initiative_id=initiative_id,
        run_id=run_id,
        outcome_quality=outcome_quality,
        kpi_achieved=kpi_achieved,
        actual_effort=actual_effort,
        notes=notes,
        recorded_by=recorded_by,
    )
    db.add(feedback)
    db.flush()

    rec = _apply_feedback_to_score(db, recommendation_id)
    if rec and run_id:
        _update_learning_weights(db, rec, outcome_quality)
        _update_connector_reliability(db, run_id, outcome_quality)

    db.commit()
    db.refresh(feedback)
    return feedback


def _apply_feedback_to_score(db: Session, recommendation_id: int) -> Recommendation | None:
    rec: Recommendation | None = db.get(Recommendation, recommendation_id)
    if rec is None:
        return None
    feedbacks = db.scalars(select(OutcomeFeedback).where(OutcomeFeedback.recommendation_id == recommendation_id)).all()
    if not feedbacks:
        return rec
    avg_quality = sum(f.outcome_quality for f in feedbacks) / len(feedbacks)
    quality_scaled = avg_quality * 5.0
    original_score = rec.total_score
    adjusted = round(original_score * (1 - _FEEDBACK_WEIGHT) + quality_scaled * _FEEDBACK_WEIGHT, 2)
    rec.total_score = adjusted
    breakdown = json.loads(rec.score_breakdown_json) if rec.score_breakdown_json else {}
    breakdown["outcome_feedback_avg"] = round(avg_quality, 3)
    breakdown["outcome_feedback_count"] = len(feedbacks)
    breakdown["score_adjusted"] = adjusted
    rec.score_breakdown_json = json.dumps(breakdown)
    db.add(rec)
    logger.info("Recommendation %d score adjusted: %.2f → %.2f (feedback avg=%.2f)", recommendation_id, original_score, adjusted, avg_quality)
    return rec


def _update_learning_weights(db: Session, rec: Recommendation, outcome_quality: float) -> None:
    """Update per-category LearningWeight rows used by the decision engine."""
    from db.models import AnalysisRun
    run = db.get(AnalysisRun, rec.run_id) if rec.run_id else None
    strategy_profile = "balanced"
    if run:
        try:
            import json as _json
            decision = _json.loads(run.decision_json)
            strategy_profile = decision.get("strategy_profile") or decision.get("metadata", {}).get("strategy_profile") or "balanced"
        except Exception:
            pass

    category = rec.category or "GENERAL"
    existing = db.scalar(
        select(LearningWeight).where(
            LearningWeight.category == category,
            LearningWeight.strategy_profile == strategy_profile,
        )
    )
    if existing is None:
        existing = LearningWeight(category=category, strategy_profile=strategy_profile, avg_outcome_quality=outcome_quality, sample_count=1)
    else:
        # Incremental average
        n = existing.sample_count
        existing.avg_outcome_quality = round((existing.avg_outcome_quality * n + outcome_quality) / (n + 1), 4)
        existing.sample_count = n + 1
        # Multiplier: quality > 0.7 → boost, < 0.4 → penalize
        existing.multiplier = round(0.7 + 0.6 * existing.avg_outcome_quality, 3)
    db.add(existing)
    logger.info("LearningWeight updated: category=%s profile=%s avg=%.3f n=%d", category, strategy_profile, existing.avg_outcome_quality, existing.sample_count)


def _update_connector_reliability(db: Session, run_id: int, outcome_quality: float) -> None:
    """Adjust reliability scores for connectors that contributed signals to this run."""
    signals = db.scalars(
        select(IngestedSignal).where(IngestedSignal.created_at.isnot(None)).limit(50)
    ).all()
    connector_names = {sig.connector_name for sig in signals}
    for name in connector_names:
        state = db.scalar(select(ConnectorState).where(ConnectorState.name == name))
        if state is None:
            continue
        # EMA update: 90% old + 10% new quality signal
        state.reliability_score = round(state.reliability_score * 0.9 + outcome_quality * 0.1, 4)
        db.add(state)
    if connector_names:
        logger.info("Connector reliability updated for: %s", connector_names)


def get_feedback_summary(db: Session, recommendation_id: int) -> dict[str, Any]:
    feedbacks = db.scalars(select(OutcomeFeedback).where(OutcomeFeedback.recommendation_id == recommendation_id)).all()
    if not feedbacks:
        return {"count": 0, "avg_quality": None, "kpi_achieved_rate": None}
    avg_quality = sum(f.outcome_quality for f in feedbacks) / len(feedbacks)
    kpi_achieved = [f for f in feedbacks if f.kpi_achieved is not None]
    kpi_rate = sum(1 for f in kpi_achieved if f.kpi_achieved) / len(kpi_achieved) if kpi_achieved else None
    return {
        "count": len(feedbacks),
        "avg_quality": round(avg_quality, 3),
        "kpi_achieved_rate": round(kpi_rate, 3) if kpi_rate is not None else None,
    }
