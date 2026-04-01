"""api/routes/initiatives.py — /initiatives/*, /outcomes, /requirements/* endpoints."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from auth.jwt_auth import ActorContext, require_write
from db.database import SessionLocal
from db.models import AuditLog, Initiative, Outcome, Requirement

router = APIRouter(tags=["initiatives"])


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


class InitiativeResponse(BaseModel):
    id: int
    run_id: int
    recommendation_id: int | None
    title: str
    summary: str
    owner_role: str
    priority: str
    status: str
    execution_notes: str
    approved_by: str | None
    approved_at: datetime | None
    executed_by: str | None
    executed_at: datetime | None


class InitiativeStatusUpdateRequest(BaseModel):
    status: str
    notes: str | None = None


class OutcomeCreateRequest(BaseModel):
    metric_name: str
    baseline_value: float | None = None
    current_value: float | None = None
    target_value: float | None = None
    unit: str | None = None
    status: str = "tracking"
    notes: str | None = None


class OutcomeResponse(BaseModel):
    id: int
    initiative_id: int
    run_id: int | None
    metric_name: str
    baseline_value: float | None
    current_value: float | None
    target_value: float | None
    unit: str | None
    status: str
    notes: str
    recorded_at: datetime


class RequirementResponse(BaseModel):
    id: int
    run_id: int
    recommendation_id: int | None
    title: str
    type: str
    status: str
    problem_statement: str
    impact: str
    business_impact: str
    technical_impact: str
    proposed_requirement: str
    priority: str
    effort: str
    feasibility: float
    kpi_success_metric: str
    owner_suggestion: str
    evidence: list[str]
    affected_users_systems: list[str]
    dependencies: list[str]
    risks: list[str]
    implementation_notes: str


def _serialize_initiative(r: Initiative) -> InitiativeResponse:
    return InitiativeResponse(id=r.id, run_id=r.run_id, recommendation_id=r.recommendation_id, title=r.title, summary=r.summary, owner_role=r.owner_role, priority=r.priority, status=r.status, execution_notes=r.execution_notes, approved_by=r.approved_by, approved_at=r.approved_at, executed_by=r.executed_by, executed_at=r.executed_at)


def _serialize_outcome(o: Outcome) -> OutcomeResponse:
    return OutcomeResponse(id=o.id, initiative_id=o.initiative_id, run_id=o.run_id, metric_name=o.metric_name, baseline_value=o.baseline_value, current_value=o.current_value, target_value=o.target_value, unit=o.unit, status=o.status, notes=o.notes, recorded_at=o.recorded_at)


def _serialize_requirement(r: Requirement) -> RequirementResponse:
    return RequirementResponse(id=r.id, run_id=r.run_id, recommendation_id=r.recommendation_id, title=r.title, type=r.type, status=r.status, problem_statement=r.problem_statement, impact=r.impact, business_impact=r.business_impact, technical_impact=r.technical_impact, proposed_requirement=r.proposed_requirement, priority=r.priority, effort=r.effort, feasibility=r.feasibility, kpi_success_metric=r.kpi_success_metric, owner_suggestion=r.owner_suggestion, evidence=_load_json(r.evidence_json, []), affected_users_systems=_load_json(r.affected_entities_json, []), dependencies=_load_json(r.dependencies_json, []), risks=_load_json(r.risks_json, []), implementation_notes=r.implementation_notes)


@router.get("/requirements", response_model=list[RequirementResponse])
def list_requirements(run_id: int | None = None, db: Session = Depends(get_db)) -> list[RequirementResponse]:
    query = select(Requirement).order_by(desc(Requirement.created_at))
    if run_id is not None:
        query = query.where(Requirement.run_id == run_id)
    return [_serialize_requirement(r) for r in db.scalars(query).all()]


@router.get("/requirements/{requirement_id}", response_model=RequirementResponse)
def get_requirement(requirement_id: int, db: Session = Depends(get_db)) -> RequirementResponse:
    record = db.get(Requirement, requirement_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Requirement not found.")
    return _serialize_requirement(record)


@router.get("/initiatives", response_model=list[InitiativeResponse])
def list_initiatives(run_id: int | None = None, db: Session = Depends(get_db)) -> list[InitiativeResponse]:
    query = select(Initiative).order_by(desc(Initiative.created_at))
    if run_id is not None:
        query = query.where(Initiative.run_id == run_id)
    return [_serialize_initiative(r) for r in db.scalars(query).all()]


@router.get("/initiatives/{initiative_id}", response_model=InitiativeResponse)
def get_initiative(initiative_id: int, db: Session = Depends(get_db)) -> InitiativeResponse:
    record = db.get(Initiative, initiative_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Initiative not found.")
    return _serialize_initiative(record)


@router.post("/initiatives/{initiative_id}/status", response_model=InitiativeResponse)
def update_initiative_status(initiative_id: int, payload: InitiativeStatusUpdateRequest, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)) -> InitiativeResponse:
    record = db.get(Initiative, initiative_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Initiative not found.")
    record.status = payload.status.upper()
    if payload.notes:
        record.execution_notes = payload.notes
    db.add(record)
    db.add(AuditLog(actor=actor.actor, actor_role=actor.role, action="INITIATIVE_STATUS_UPDATED", entity_type="initiative", entity_id=record.id, run_id=record.run_id, status="success", details_json=json.dumps({"status": record.status}, default=_json_default)))
    db.commit()
    db.refresh(record)
    return _serialize_initiative(record)


@router.post("/initiatives/{initiative_id}/outcomes", response_model=OutcomeResponse)
def create_outcome(initiative_id: int, payload: OutcomeCreateRequest, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)) -> OutcomeResponse:
    initiative = db.get(Initiative, initiative_id)
    if initiative is None:
        raise HTTPException(status_code=404, detail="Initiative not found.")
    record = Outcome(initiative_id=initiative_id, run_id=initiative.run_id, metric_name=payload.metric_name, baseline_value=payload.baseline_value, current_value=payload.current_value, target_value=payload.target_value, unit=payload.unit, status=payload.status, notes=payload.notes or "")
    db.add(record)
    db.add(AuditLog(actor=actor.actor, actor_role=actor.role, action="OUTCOME_RECORDED", entity_type="outcome", entity_id=None, run_id=initiative.run_id, status="success", details_json=json.dumps({"metric_name": payload.metric_name}, default=_json_default)))
    db.commit()
    db.refresh(record)
    return _serialize_outcome(record)


@router.get("/outcomes", response_model=list[OutcomeResponse])
def list_outcomes(initiative_id: int | None = None, db: Session = Depends(get_db)) -> list[OutcomeResponse]:
    query = select(Outcome).order_by(desc(Outcome.recorded_at))
    if initiative_id is not None:
        query = query.where(Outcome.initiative_id == initiative_id)
    return [_serialize_outcome(r) for r in db.scalars(query).all()]
