"""api/routes/recommendations.py — /recommendations/* endpoints."""
from __future__ import annotations

from typing import Any
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from db.database import SessionLocal
from db.models import Recommendation

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _load_json(text: str, fallback: Any) -> Any:
    import json
    try:
        return json.loads(text)
    except Exception:
        return fallback


class RecommendationSummaryResponse(BaseModel):
    id: int
    run_id: int
    title: str
    category: str
    owner: str
    priority: str
    rank: int
    status: str
    total_score: float
    feasibility: float


class RecommendationDetailResponse(RecommendationSummaryResponse):
    problem_statement: str
    impact: str
    business_impact: str
    technical_impact: str
    recommendation_text: str
    effort: str
    evidence: list[str]
    score_breakdown: dict[str, float]
    citations: list[dict[str, Any]]


def _serialize(record: Recommendation) -> RecommendationDetailResponse:
    return RecommendationDetailResponse(
        id=record.id, run_id=record.run_id, title=record.title, category=record.category,
        owner=record.owner, priority=record.priority, rank=record.rank, status=record.status,
        total_score=record.total_score, feasibility=record.feasibility,
        problem_statement=record.problem_statement, impact=record.impact,
        business_impact=record.business_impact, technical_impact=record.technical_impact,
        recommendation_text=record.recommendation_text, effort=record.effort,
        evidence=_load_json(record.evidence_json, []),
        score_breakdown=_load_json(record.score_breakdown_json, {}),
        citations=_load_json(record.citations_json, []),
    )


@router.get("", response_model=list[RecommendationSummaryResponse])
def list_recommendations(run_id: int | None = None, limit: int = 50, db: Session = Depends(get_db)) -> list[RecommendationSummaryResponse]:
    query = select(Recommendation).order_by(desc(Recommendation.created_at)).limit(max(1, min(limit, 200)))
    if run_id is not None:
        query = query.where(Recommendation.run_id == run_id)
    return [RecommendationSummaryResponse(id=r.id, run_id=r.run_id, title=r.title, category=r.category, owner=r.owner, priority=r.priority, rank=r.rank, status=r.status, total_score=r.total_score, feasibility=r.feasibility) for r in db.scalars(query).all()]


@router.get("/{recommendation_id}", response_model=RecommendationDetailResponse)
def get_recommendation(recommendation_id: int, db: Session = Depends(get_db)) -> RecommendationDetailResponse:
    record = db.get(Recommendation, recommendation_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Recommendation not found.")
    return _serialize(record)
