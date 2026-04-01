"""api/routes/cto.py — CTO domain routes: /cto/*"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from auth.jwt_auth import ActorContext, require_permission, resolve_actor
from db.database import SessionLocal
from db.models import Initiative, KpiMapping, Outcome, TaskItem
from services import cto_service
from services.domain_service import get_initiatives, get_kpi_with_outcomes, get_tasks

router = APIRouter(prefix="/cto", tags=["cto"])

require_cto = require_permission("cto")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class InitiativeCreate(BaseModel):
    title: str
    summary: str
    priority: str = "P1"
    run_id: int


class TaskResponse(BaseModel):
    id: int
    created_at: datetime
    domain: str
    title: str
    description: str
    status: str
    priority: str
    assigned_owner: str | None
    initiative_id: int | None
    blocked: bool
    due_at: datetime | None


class KpiResponse(BaseModel):
    id: int
    kpi_name: str
    domain: str
    owner_role: str
    target_value: float | None
    unit: str | None
    initiative_id: int | None
    current_value: float | None
    status: str


class InitiativeResponse(BaseModel):
    id: int
    created_at: datetime
    domain: str
    title: str
    summary: str
    owner_role: str
    priority: str
    status: str


def _task(r: TaskItem) -> TaskResponse:
    return TaskResponse(
        id=r.id, created_at=r.created_at, domain=r.domain,
        title=r.title, description=r.description, status=r.status,
        priority=r.priority, assigned_owner=r.assigned_owner,
        initiative_id=r.initiative_id, blocked=r.blocked, due_at=r.due_at,
    )


def _initiative(r: Initiative) -> InitiativeResponse:
    return InitiativeResponse(
        id=r.id, created_at=r.created_at, domain=r.domain,
        title=r.title, summary=r.summary, owner_role=r.owner_role,
        priority=r.priority, status=r.status,
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/dashboard")
def cto_dashboard(
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_cto),
) -> dict[str, Any]:
    return cto_service.get_dashboard(db)


@router.get("/tasks", response_model=list[TaskResponse])
def cto_tasks(
    status: str | None = None,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_cto),
) -> list[TaskResponse]:
    return [_task(t) for t in get_tasks(db, "CTO", status=status)]


@router.get("/kpis", response_model=list[KpiResponse])
def cto_kpis(
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_cto),
) -> list[KpiResponse]:
    return [KpiResponse(**k) for k in get_kpi_with_outcomes(db, "CTO")]


@router.get("/initiatives", response_model=list[InitiativeResponse])
def cto_initiatives(
    status: str | None = None,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_cto),
) -> list[InitiativeResponse]:
    return [_initiative(i) for i in get_initiatives(db, "CTO", status=status)]


@router.get("/incidents")
def cto_incidents(
    hours: int = Query(default=48, ge=1, le=168),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_cto),
) -> list[dict[str, Any]]:
    return cto_service.get_incidents(db, hours=hours)


@router.get("/infra")
def cto_infra(
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_cto),
) -> dict[str, Any]:
    return cto_service.get_infra_status(db)


@router.post("/initiative", response_model=InitiativeResponse)
def cto_create_initiative(
    payload: InitiativeCreate,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_cto),
) -> InitiativeResponse:
    from db.models import AnalysisRun
    if db.get(AnalysisRun, payload.run_id) is None:
        raise HTTPException(status_code=422, detail=f"run_id {payload.run_id} does not exist.")
    record = cto_service.create_initiative(
        db, title=payload.title, summary=payload.summary,
        priority=payload.priority, run_id=payload.run_id, actor=actor.actor,
    )
    return _initiative(record)
