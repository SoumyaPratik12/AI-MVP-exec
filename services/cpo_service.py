"""services/cpo_service.py — CPO domain service: roadmap, features, customer insights, churn."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import and_, desc, func, select
from sqlalchemy.orm import Session

from db.models import IngestedSignal, Initiative, KpiMapping, Outcome, TaskItem
from services.domain_service import (
    _CPO_CONNECTORS, get_connector_health, get_initiatives,
    get_kpi_with_outcomes, get_signal_summary, get_signals,
    get_task_counts, get_tasks,
)

DOMAIN = "CPO"

DEFAULT_CPO_KPIS = [
    {"kpi_name": "monthly_active_users", "unit": "users", "owner_role": "CPO"},
    {"kpi_name": "trial_to_paid_conversion", "unit": "%", "owner_role": "CPO"},
    {"kpi_name": "monthly_churn_rate", "unit": "%", "owner_role": "CPO"},
    {"kpi_name": "net_revenue_retention", "unit": "%", "owner_role": "CPO"},
    {"kpi_name": "feature_adoption_rate", "unit": "%", "owner_role": "CPO"},
    {"kpi_name": "customer_satisfaction_score", "unit": "score", "owner_role": "CPO"},
]


def get_dashboard(db: Session) -> dict[str, Any]:
    task_counts = get_task_counts(db, DOMAIN)
    signal_summary = get_signal_summary(db, _CPO_CONNECTORS, hours=24)
    kpis = get_kpi_with_outcomes(db, DOMAIN)
    initiatives = get_initiatives(db, DOMAIN)
    connectors = get_connector_health(db, _CPO_CONNECTORS)

    churn_signals = _count_churn_signals(db, hours=48)
    friction_signals = _count_friction_signals(db, hours=48)
    expansion_signals = _count_expansion_signals(db, hours=48)

    return {
        "domain": DOMAIN,
        "task_summary": task_counts,
        "open_tasks": task_counts.get("OPEN", 0) + task_counts.get("IN_PROGRESS", 0),
        "blocked_tasks": task_counts.get("BLOCKED", 0),
        "active_initiatives": sum(1 for i in initiatives if i.status in ("APPROVED", "IN_PROGRESS")),
        "kpi_count": len(kpis),
        "kpis_at_risk": sum(1 for k in kpis if k["status"] in ("at_risk", "breached")),
        "signal_summary": signal_summary,
        "churn_signals_48h": churn_signals,
        "friction_signals_48h": friction_signals,
        "expansion_signals_48h": expansion_signals,
        "connector_health": connectors,
        "product_health": _product_health(churn_signals, friction_signals, signal_summary),
    }


def get_roadmap(db: Session) -> dict[str, Any]:
    """Return initiatives bucketed into now/next/later by priority and status."""
    initiatives = get_initiatives(db, DOMAIN)
    now = [i for i in initiatives if i.priority == "P0" and i.status in ("APPROVED", "IN_PROGRESS")]
    next_ = [i for i in initiatives if i.priority == "P1"]
    later = [i for i in initiatives if i.priority in ("P2", "P3")]
    backlog = [i for i in initiatives if i.status == "PENDING_APPROVAL"]

    def _serialize(i: Initiative) -> dict:
        return {"id": i.id, "title": i.title, "priority": i.priority,
                "status": i.status, "owner_role": i.owner_role, "domain": i.domain}

    return {
        "now": [_serialize(i) for i in now],
        "next": [_serialize(i) for i in next_],
        "later": [_serialize(i) for i in later],
        "backlog": [_serialize(i) for i in backlog],
        "total": len(initiatives),
    }


def get_features(db: Session) -> list[dict[str, Any]]:
    """Return feature-level KPIs with adoption status."""
    kpis = get_kpi_with_outcomes(db, DOMAIN)
    adoption_kpis = [k for k in kpis if "adoption" in k["kpi_name"].lower() or "usage" in k["kpi_name"].lower()]
    return adoption_kpis or kpis  # fall back to all CPO KPIs if no adoption-specific ones


def get_customer_insights(db: Session) -> dict[str, Any]:
    churn_signals = get_signals(db, {"zendesk", "hubspot"}, hours=72)
    expansion_signals = [s for s in churn_signals if s.signal_type == "expansion_signal"]
    churn_risk = [s for s in churn_signals if s.signal_type in ("churn_signal", "churn_risk")]
    friction = [s for s in churn_signals if s.signal_type == "user_friction"]

    return {
        "churn_risk_count": len(churn_risk),
        "expansion_signal_count": len(expansion_signals),
        "friction_signal_count": len(friction),
        "churn_risk_signals": [
            {"id": s.id, "summary": s.summary, "severity": s.severity,
             "entity_ref": s.entity_ref, "created_at": s.created_at.isoformat()}
            for s in churn_risk[:10]
        ],
        "expansion_signals": [
            {"id": s.id, "summary": s.summary, "entity_ref": s.entity_ref,
             "created_at": s.created_at.isoformat()}
            for s in expansion_signals[:10]
        ],
        "top_friction_themes": _top_friction_themes(friction),
    }


def create_initiative(db: Session, *, title: str, summary: str, priority: str, run_id: int, actor: str) -> Initiative:
    record = Initiative(
        run_id=run_id, domain=DOMAIN, title=title, summary=summary,
        owner_role="CPO", priority=priority.upper(), status="PENDING_APPROVAL",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _count_churn_signals(db: Session, hours: int) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    return db.scalar(
        select(func.count(IngestedSignal.id)).where(
            and_(
                IngestedSignal.signal_type.in_(["churn_signal", "churn_risk"]),
                IngestedSignal.created_at >= cutoff,
            )
        )
    ) or 0


def _count_friction_signals(db: Session, hours: int) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    return db.scalar(
        select(func.count(IngestedSignal.id)).where(
            and_(
                IngestedSignal.signal_type == "user_friction",
                IngestedSignal.created_at >= cutoff,
            )
        )
    ) or 0


def _count_expansion_signals(db: Session, hours: int) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    return db.scalar(
        select(func.count(IngestedSignal.id)).where(
            and_(
                IngestedSignal.signal_type == "expansion_signal",
                IngestedSignal.created_at >= cutoff,
            )
        )
    ) or 0


def _product_health(churn: int, friction: int, signal_summary: dict) -> str:
    if churn >= 5 or signal_summary.get("critical", 0) >= 2:
        return "at_risk"
    if churn >= 2 or friction >= 5:
        return "needs_attention"
    return "healthy"


def _top_friction_themes(signals: list[IngestedSignal]) -> list[str]:
    keywords = ["onboarding", "export", "slow", "error", "confusing", "broken", "crash"]
    theme_counts: dict[str, int] = {}
    for s in signals:
        text = s.summary.lower()
        for kw in keywords:
            if kw in text:
                theme_counts[kw] = theme_counts.get(kw, 0) + 1
    return sorted(theme_counts, key=lambda k: -theme_counts[k])[:5]
