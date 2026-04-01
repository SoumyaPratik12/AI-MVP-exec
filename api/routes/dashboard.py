"""api/routes/dashboard.py — /dashboard/*, /health, /auth/config, /market-signals, /innovations, /audit-logs."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from auth.jwt_auth import ActorContext, require_write, resolve_actor
from config.settings import AUTH_ENABLED, DATABASE_URL, MOCK_MODE, OPENAI_MODEL, WRITE_ALLOWED_ROLES
from db.database import SessionLocal
from db.models import (
    AnalysisRun, AuditLog, Initiative, InnovationOpportunity,
    MarketSignal, Outcome, Recommendation,
)
from orchestrator.decision_engine import STRATEGY_PROFILES

router = APIRouter(tags=["dashboard"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _load_json(text: str, fallback: Any) -> Any:
    try:
        return json.loads(text)
    except Exception:
        return fallback


def _json_default(value: Any):
    if hasattr(value, "item"):
        return value.item()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    raise TypeError(f"Not serializable: {type(value)}")


class HealthResponse(BaseModel):
    status: str = "ok"
    database: str
    default_mock_mode: bool
    default_model: str


class AuthConfigResponse(BaseModel):
    auth_enabled: bool
    write_allowed_roles: list[str]
    supported_strategy_profiles: list[str]
    required_header: str = "X-API-Key"
    actor_header: str = "X-Actor-Name"
    actor_role_header: str = "X-Actor-Role"


class DashboardOverviewResponse(BaseModel):
    total_runs: int
    pending_runs: int
    approved_runs: int
    executed_runs: int
    recommendations: int
    initiatives: int
    tracked_outcomes: int
    innovation_opportunities: int
    latest_run_id: int | None


class InnovationResponse(BaseModel):
    id: int
    run_id: int
    title: str
    status: str
    priority: str
    confidence_score: float
    summary: str
    evidence: list[str]
    validation_plan: str
    recommendation: str
    cluster_id: str | None = None


class MarketSignalCreateRequest(BaseModel):
    source_type: str
    title: str
    summary: str
    impact_level: str = "medium"
    metadata: dict[str, Any] = Field(default_factory=dict)


class MarketSignalResponse(BaseModel):
    id: int
    created_at: datetime
    source_type: str
    title: str
    summary: str
    impact_level: str
    metadata: dict[str, Any]


class AuditLogResponse(BaseModel):
    id: int
    created_at: datetime
    actor: str
    actor_role: str
    action: str
    entity_type: str
    entity_id: int | None
    run_id: int | None
    status: str
    details: dict[str, Any]


class LearningWeightResponse(BaseModel):
    category: str
    strategy_profile: str
    avg_outcome_quality: float
    sample_count: int
    multiplier: float
    updated_at: datetime


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    db_driver = DATABASE_URL.split("://", 1)[0] if "://" in DATABASE_URL else "unknown"
    return HealthResponse(database=db_driver, default_mock_mode=MOCK_MODE, default_model=OPENAI_MODEL)


@router.get("/auth/config", response_model=AuthConfigResponse)
def auth_config() -> AuthConfigResponse:
    return AuthConfigResponse(auth_enabled=AUTH_ENABLED, write_allowed_roles=list(WRITE_ALLOWED_ROLES), supported_strategy_profiles=sorted(STRATEGY_PROFILES.keys()))


@router.get("/dashboard/overview", response_model=DashboardOverviewResponse)
def dashboard_overview(db: Session = Depends(get_db)) -> DashboardOverviewResponse:
    latest = db.scalar(select(AnalysisRun).order_by(desc(AnalysisRun.created_at)).limit(1))
    return DashboardOverviewResponse(
        total_runs=db.scalar(select(func.count(AnalysisRun.id))) or 0,
        pending_runs=db.scalar(select(func.count(AnalysisRun.id)).where(AnalysisRun.status == "PENDING_CEO_APPROVAL")) or 0,
        approved_runs=db.scalar(select(func.count(AnalysisRun.id)).where(AnalysisRun.status == "APPROVED")) or 0,
        executed_runs=db.scalar(select(func.count(AnalysisRun.id)).where(AnalysisRun.status == "EXECUTED")) or 0,
        recommendations=db.scalar(select(func.count(Recommendation.id))) or 0,
        initiatives=db.scalar(select(func.count(Initiative.id))) or 0,
        tracked_outcomes=db.scalar(select(func.count(Outcome.id))) or 0,
        innovation_opportunities=db.scalar(select(func.count(InnovationOpportunity.id))) or 0,
        latest_run_id=latest.id if latest else None,
    )


@router.get("/innovations", response_model=list[InnovationResponse])
def list_innovations(run_id: int | None = None, db: Session = Depends(get_db)) -> list[InnovationResponse]:
    query = select(InnovationOpportunity).order_by(desc(InnovationOpportunity.created_at))
    if run_id is not None:
        query = query.where(InnovationOpportunity.run_id == run_id)
    return [
        InnovationResponse(
            id=r.id, run_id=r.run_id, title=r.title, status=r.status, priority=r.priority,
            confidence_score=r.confidence_score, summary=r.summary,
            evidence=_load_json(r.evidence_json, []),
            validation_plan=r.validation_plan, recommendation=r.recommendation,
            cluster_id=getattr(r, "cluster_id", None),
        )
        for r in db.scalars(query).all()
    ]


@router.post("/market-signals", response_model=MarketSignalResponse)
def create_market_signal(payload: MarketSignalCreateRequest, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)) -> MarketSignalResponse:
    record = MarketSignal(source_type=payload.source_type, title=payload.title, summary=payload.summary, impact_level=payload.impact_level, metadata_json=json.dumps(payload.metadata, default=_json_default))
    db.add(record)
    db.add(AuditLog(actor=actor.actor, actor_role=actor.role, action="MARKET_SIGNAL_CREATED", entity_type="market_signal", entity_id=None, status="success", details_json=json.dumps({"source_type": payload.source_type}, default=_json_default)))
    db.commit()
    db.refresh(record)
    return MarketSignalResponse(id=record.id, created_at=record.created_at, source_type=record.source_type, title=record.title, summary=record.summary, impact_level=record.impact_level, metadata=_load_json(record.metadata_json, {}))


@router.get("/market-signals", response_model=list[MarketSignalResponse])
def list_market_signals(limit: int = 50, db: Session = Depends(get_db)) -> list[MarketSignalResponse]:
    records = db.scalars(select(MarketSignal).order_by(desc(MarketSignal.created_at)).limit(max(1, min(limit, 200)))).all()
    return [MarketSignalResponse(id=r.id, created_at=r.created_at, source_type=r.source_type, title=r.title, summary=r.summary, impact_level=r.impact_level, metadata=_load_json(r.metadata_json, {})) for r in records]


@router.get("/audit-logs", response_model=list[AuditLogResponse])
def list_audit_logs(limit: int = Query(default=50, ge=1, le=200), run_id: int | None = None, db: Session = Depends(get_db), actor: ActorContext = Depends(resolve_actor)) -> list[AuditLogResponse]:
    query = select(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit)
    if run_id is not None:
        query = query.where(AuditLog.run_id == run_id)
    return [AuditLogResponse(id=r.id, created_at=r.created_at, actor=r.actor, actor_role=r.actor_role, action=r.action, entity_type=r.entity_type, entity_id=r.entity_id, run_id=r.run_id, status=r.status, details=_load_json(r.details_json, {})) for r in db.scalars(query).all()]


@router.get("/learning/weights", response_model=list[LearningWeightResponse])
def list_learning_weights(db: Session = Depends(get_db), actor: ActorContext = Depends(resolve_actor)) -> list[LearningWeightResponse]:
    from db.models import LearningWeight
    rows = db.scalars(select(LearningWeight).order_by(LearningWeight.strategy_profile, LearningWeight.category)).all()
    return [LearningWeightResponse(category=r.category, strategy_profile=r.strategy_profile, avg_outcome_quality=r.avg_outcome_quality, sample_count=r.sample_count, multiplier=r.multiplier, updated_at=r.updated_at) for r in rows]
