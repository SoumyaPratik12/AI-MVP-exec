"""api/routes/feedback.py — Outcome feedback endpoints."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from auth.jwt_auth import ActorContext, require_write, resolve_actor
from db.database import SessionLocal
from db.models import OutcomeFeedback, Recommendation
from services.feedback import get_feedback_summary, record_feedback

router = APIRouter(prefix="/feedback", tags=["feedback"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class FeedbackCreateRequest(BaseModel):
    outcome_quality: float = Field(..., ge=0.0, le=1.0)
    kpi_achieved: bool | None = None
    actual_effort: str | None = None
    notes: str = ""
    initiative_id: int | None = None


class FeedbackResponse(BaseModel):
    id: int
    recommendation_id: int
    initiative_id: int | None
    run_id: int | None
    outcome_quality: float
    kpi_achieved: bool | None
    actual_effort: str | None
    notes: str
    recorded_by: str
    created_at: datetime


class FeedbackSummaryResponse(BaseModel):
    recommendation_id: int
    count: int
    avg_quality: float | None
    kpi_achieved_rate: float | None


@router.post("/recommendations/{recommendation_id}", response_model=FeedbackResponse)
def create_feedback(
    recommendation_id: int,
    payload: FeedbackCreateRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_write),
) -> FeedbackResponse:
    rec = db.get(Recommendation, recommendation_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Recommendation not found.")
    fb = record_feedback(
        db,
        recommendation_id=recommendation_id,
        initiative_id=payload.initiative_id,
        run_id=rec.run_id,
        outcome_quality=payload.outcome_quality,
        kpi_achieved=payload.kpi_achieved,
        actual_effort=payload.actual_effort,
        notes=payload.notes,
        recorded_by=actor.actor,
    )
    return FeedbackResponse(
        id=fb.id, recommendation_id=fb.recommendation_id, initiative_id=fb.initiative_id,
        run_id=fb.run_id, outcome_quality=fb.outcome_quality, kpi_achieved=fb.kpi_achieved,
        actual_effort=fb.actual_effort, notes=fb.notes, recorded_by=fb.recorded_by, created_at=fb.created_at,
    )


@router.get("/recommendations/{recommendation_id}/summary", response_model=FeedbackSummaryResponse)
def feedback_summary(recommendation_id: int, db: Session = Depends(get_db), actor: ActorContext = Depends(resolve_actor)) -> FeedbackSummaryResponse:
    summary = get_feedback_summary(db, recommendation_id)
    return FeedbackSummaryResponse(recommendation_id=recommendation_id, **summary)
