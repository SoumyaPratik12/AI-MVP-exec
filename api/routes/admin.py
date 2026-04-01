"""api/routes/admin.py — Admin CRUD routes for Teams, Ownership, Workflow Rules, KPI Mappings, and Tasks."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from auth.jwt_auth import ActorContext, require_permission, require_write
from connectors.registry import available as available_connectors
from db.database import SessionLocal
from db.models import AnalysisRun, AuditLog, ConnectorState, Initiative, KpiMapping, OwnershipMap, TaskItem, Team, TeamMember, WorkflowRule

router = APIRouter(prefix="/admin", tags=["admin"])

require_admin = require_permission("admin")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _j(text: str, fallback: Any = None) -> Any:
    try:
        return json.loads(text)
    except Exception:
        return fallback if fallback is not None else {}


def _jd(value: Any) -> str:
    return json.dumps(value, default=str)


def _snap(obj: Any, fields: list[str]) -> dict:
    """Snapshot named fields from a model instance."""
    return {f: getattr(obj, f, None) for f in fields}


def _audit(
    db: Session,
    *,
    actor: ActorContext,
    action: str,
    entity_type: str,
    entity_id: int | None,
    source_ip: str | None = None,
    prev: dict | None = None,
    next_: dict | None = None,
    extra: dict | None = None,
) -> None:
    details: dict = {"timestamp": datetime.now(timezone.utc).isoformat()}
    if source_ip:
        details["source_ip"] = source_ip
    if prev:
        details["old"] = {k: str(v) if hasattr(v, 'isoformat') else v for k, v in prev.items()}
    if next_:
        details["new"] = {k: str(v) if hasattr(v, 'isoformat') else v for k, v in next_.items()}
    if extra:
        details.update(extra)
    db.add(AuditLog(
        actor=actor.actor,
        actor_role=actor.role,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        status="success",
        details_json=json.dumps(details, default=str),
    ))


def _ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    return forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else None)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

_VALID_ENTITY_TYPES = {"initiative", "service", "product", "kpi"}
_VALID_TRIGGER_TYPES = {"kpi_breach", "incident", "ticket_spike", "schedule"}
_VALID_TASK_PRIORITIES = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
_TASK_TITLE_MAX = 200
_TASK_DESC_MAX = 2000


class TeamCreate(BaseModel):
    name: str
    function: str = "engineering"
    manager_name: str | None = None

class TeamUpdate(BaseModel):
    name: str | None = None
    function: str | None = None
    manager_name: str | None = None
    is_active: bool | None = None

class TeamMemberCreate(BaseModel):
    actor_name: str
    role: str = "ANALYST"
    capacity_pct: float = 100.0

class TeamResponse(BaseModel):
    id: int
    created_at: datetime
    name: str
    function: str
    manager_name: str | None
    is_active: bool
    members: list[dict] = Field(default_factory=list)

class OwnershipCreate(BaseModel):
    entity_type: str
    entity_ref: str
    team_id: int | None = None
    owner_name: str
    owner_role: str = "MANAGER"

class OwnershipUpdate(BaseModel):
    team_id: int | None = None
    owner_name: str | None = None
    owner_role: str | None = None

class OwnershipResponse(BaseModel):
    id: int
    created_at: datetime
    entity_type: str
    entity_ref: str
    team_id: int | None
    owner_name: str
    owner_role: str

class WorkflowRuleCreate(BaseModel):
    name: str
    trigger_type: str
    condition: dict = Field(default_factory=dict)
    action: dict | list = Field(default_factory=dict)
    enabled: bool = True
    schedule_interval_minutes: int = 60
    domain: str = "SHARED"

class WorkflowRuleUpdate(BaseModel):
    name: str | None = None
    trigger_type: str | None = None
    condition: dict | None = None
    action: dict | None = None
    enabled: bool | None = None
    schedule_interval_minutes: int | None = None
    domain: str | None = None

class WorkflowRuleResponse(BaseModel):
    id: int
    created_at: datetime
    name: str
    trigger_type: str
    condition: dict
    action: Any
    enabled: bool
    schedule_interval_minutes: int
    domain: str

class KpiMappingCreate(BaseModel):
    kpi_name: str
    domain: str = "product"
    initiative_id: int | None = None
    owner_role: str = "CPO"
    target_value: float | None = None
    unit: str | None = None

class KpiMappingUpdate(BaseModel):
    kpi_name: str | None = None
    domain: str | None = None
    initiative_id: int | None = None
    owner_role: str | None = None
    target_value: float | None = None
    unit: str | None = None

class KpiMappingResponse(BaseModel):
    id: int
    created_at: datetime
    kpi_name: str
    domain: str
    initiative_id: int | None
    owner_role: str
    target_value: float | None
    unit: str | None

class TaskCreate(BaseModel):
    title: str
    description: str = ""
    priority: str = "MEDIUM"
    domain: str = "SHARED"
    assigned_team_id: int | None = None
    assigned_owner: str | None = None
    initiative_id: int | None = None
    due_at: datetime | None = None

class TaskUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    status: str | None = None
    priority: str | None = None
    domain: str | None = None
    assigned_team_id: int | None = None
    assigned_owner: str | None = None
    blocked: bool | None = None
    blocked_reason: str | None = None
    due_at: datetime | None = None

class TaskResponse(BaseModel):
    id: int
    created_at: datetime
    domain: str
    title: str
    description: str
    status: str
    priority: str
    assigned_team_id: int | None
    assigned_owner: str | None
    initiative_id: int | None
    due_at: datetime | None
    blocked: bool
    blocked_reason: str | None
    completed_at: datetime | None

class ConnectorUpdate(BaseModel):
    display_name: str | None = None
    schedule_interval_minutes: int | None = None
    status: str | None = None
    config: dict | None = None

class ConnectorResponse(BaseModel):
    id: int
    name: str
    display_name: str
    source_type: str
    status: str
    schedule_interval_minutes: int
    last_synced_at: datetime | None
    last_error: str | None
    reliability_score: float
    config: dict


# ---------------------------------------------------------------------------
# Serializers
# ---------------------------------------------------------------------------

def _team(r: Team, members: list[TeamMember]) -> TeamResponse:
    return TeamResponse(
        id=r.id, created_at=r.created_at, name=r.name, function=r.function,
        manager_name=r.manager_name, is_active=r.is_active,
        members=[{"id": m.id, "actor_name": m.actor_name, "role": m.role, "capacity_pct": m.capacity_pct} for m in members],
    )

def _ownership(r: OwnershipMap) -> OwnershipResponse:
    return OwnershipResponse(id=r.id, created_at=r.created_at, entity_type=r.entity_type, entity_ref=r.entity_ref, team_id=r.team_id, owner_name=r.owner_name, owner_role=r.owner_role)

def _rule(r: WorkflowRule) -> WorkflowRuleResponse:
    action_raw = _j(r.action_json, {})
    return WorkflowRuleResponse(id=r.id, created_at=r.created_at, name=r.name, trigger_type=r.trigger_type, condition=_j(r.condition_json, {}), action=action_raw, enabled=r.enabled, schedule_interval_minutes=r.schedule_interval_minutes, domain=getattr(r, 'domain', 'SHARED'))

def _kpi(r: KpiMapping) -> KpiMappingResponse:
    return KpiMappingResponse(id=r.id, created_at=r.created_at, kpi_name=r.kpi_name, domain=r.domain, initiative_id=r.initiative_id, owner_role=r.owner_role, target_value=r.target_value, unit=r.unit)

def _task(r: TaskItem) -> TaskResponse:
    return TaskResponse(id=r.id, created_at=r.created_at, domain=getattr(r, 'domain', 'SHARED'), title=r.title, description=r.description, status=r.status, priority=r.priority, assigned_team_id=r.assigned_team_id, assigned_owner=r.assigned_owner, initiative_id=r.initiative_id, due_at=r.due_at, blocked=r.blocked, blocked_reason=r.blocked_reason, completed_at=r.completed_at)

def _connector(r: ConnectorState) -> ConnectorResponse:
    return ConnectorResponse(id=r.id, name=r.name, display_name=r.display_name, source_type=r.source_type, status=r.status, schedule_interval_minutes=r.schedule_interval_minutes, last_synced_at=r.last_synced_at, last_error=r.last_error, reliability_score=r.reliability_score, config=_j(r.config_json, {}))


# ---------------------------------------------------------------------------
# Teams
# ---------------------------------------------------------------------------

@router.get("/teams", response_model=list[TeamResponse])
def list_teams(db: Session = Depends(get_db)):
    teams = db.scalars(select(Team).order_by(desc(Team.created_at))).all()
    result = []
    for t in teams:
        members = db.scalars(select(TeamMember).where(TeamMember.team_id == t.id)).all()
        result.append(_team(t, list(members)))
    return result


@router.post("/teams", response_model=TeamResponse)
def create_team(payload: TeamCreate, request: Request, db: Session = Depends(get_db), actor: ActorContext = Depends(require_admin)):
    ip = _ip(request)
    if db.scalar(select(Team).where(Team.name == payload.name)):
        raise HTTPException(status_code=409, detail=f"Team name '{payload.name}' already exists.")
    record = Team(name=payload.name, function=payload.function, manager_name=payload.manager_name)
    db.add(record)
    db.flush()
    next_ = _snap(record, ['name', 'function'])
    _audit(db, actor=actor, action="TEAM_CREATED", entity_type="team", entity_id=record.id, source_ip=ip, next_=next_)
    db.commit()
    db.refresh(record)
    return _team(record, [])


@router.patch("/teams/{team_id}", response_model=TeamResponse)
def update_team(team_id: int, payload: TeamUpdate, request: Request, db: Session = Depends(get_db), actor: ActorContext = Depends(require_admin)):
    ip = _ip(request)
    record = db.get(Team, team_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Team not found.")
    prev = _snap(record, ['name', 'function', 'is_active'])
    if payload.name and payload.name != record.name:
        if db.scalar(select(Team).where(Team.name == payload.name)):
            raise HTTPException(status_code=409, detail=f"Team name '{payload.name}' already exists.")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(record, field, value)
    next_ = _snap(record, ['name', 'function', 'is_active'])
    _audit(db, actor=actor, action="TEAM_UPDATED", entity_type="team", entity_id=team_id, source_ip=ip, prev=prev, next_=next_)
    db.commit()
    db.refresh(record)
    members = list(db.scalars(select(TeamMember).where(TeamMember.team_id == team_id)).all())
    return _team(record, members)


@router.delete("/teams/{team_id}", status_code=204)
def archive_team(team_id: int, request: Request, db: Session = Depends(get_db), actor: ActorContext = Depends(require_admin)):
    ip = _ip(request)
    record = db.get(Team, team_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Team not found.")
    prev = _snap(record, ['is_active'])
    record.is_active = False
    next_ = _snap(record, ['is_active'])
    _audit(db, actor=actor, action="TEAM_ARCHIVED", entity_type="team", entity_id=team_id, source_ip=ip, prev=prev, next_=next_)
    db.commit()


@router.post("/teams/{team_id}/members", response_model=TeamResponse)
def add_team_member(team_id: int, payload: TeamMemberCreate, request: Request, db: Session = Depends(get_db), actor: ActorContext = Depends(require_admin)):
    ip = _ip(request)
    if db.get(Team, team_id) is None:
        raise HTTPException(status_code=404, detail="Team not found.")
    duplicate = db.scalar(select(TeamMember).where(TeamMember.team_id == team_id, TeamMember.actor_name == payload.actor_name))
    if duplicate:
        raise HTTPException(status_code=409, detail=f"'{payload.actor_name}' is already a member of this team.")
    new_member = TeamMember(team_id=team_id, actor_name=payload.actor_name, role=payload.role, capacity_pct=payload.capacity_pct)
    db.add(new_member)
    db.flush()
    next_ = _snap(new_member, ['actor_name', 'role'])
    _audit(db, actor=actor, action="TEAM_MEMBER_ADDED", entity_type="team_member", entity_id=new_member.id, source_ip=ip, next_=next_)
    db.commit()
    record = db.get(Team, team_id)
    members = list(db.scalars(select(TeamMember).where(TeamMember.team_id == team_id)).all())
    return _team(record, members)


@router.delete("/teams/{team_id}/members/{member_id}", status_code=204)
def remove_team_member(team_id: int, member_id: int, request: Request, db: Session = Depends(get_db), actor: ActorContext = Depends(require_admin)):
    ip = _ip(request)
    record = db.get(TeamMember, member_id)
    if record is None or record.team_id != team_id:
        raise HTTPException(status_code=404, detail="Member not found.")
    _audit(db, actor=actor, action="TEAM_MEMBER_REMOVED", entity_type="team_member", entity_id=member_id, source_ip=ip)
    db.delete(record)
    db.commit()


# ---------------------------------------------------------------------------
# Ownership
# ---------------------------------------------------------------------------

@router.get("/ownership", response_model=list[OwnershipResponse])
def list_ownership(db: Session = Depends(get_db)):
    return [_ownership(r) for r in db.scalars(select(OwnershipMap).order_by(desc(OwnershipMap.created_at))).all()]


@router.post("/ownership", response_model=OwnershipResponse)
def create_ownership(payload: OwnershipCreate, request: Request, db: Session = Depends(get_db), actor: ActorContext = Depends(require_admin)):
    ip = _ip(request)
    if payload.entity_type not in _VALID_ENTITY_TYPES:
        raise HTTPException(status_code=422, detail=f"entity_type must be one of {sorted(_VALID_ENTITY_TYPES)}.")
    if payload.team_id is not None and db.get(Team, payload.team_id) is None:
        raise HTTPException(status_code=422, detail=f"team_id {payload.team_id} does not exist.")
    record = OwnershipMap(entity_type=payload.entity_type, entity_ref=payload.entity_ref, team_id=payload.team_id, owner_name=payload.owner_name, owner_role=payload.owner_role)
    db.add(record)
    db.flush()
    next_ = _snap(record, ['entity_type', 'entity_ref', 'owner_name'])
    _audit(db, actor=actor, action="OWNERSHIP_CREATED", entity_type="ownership", entity_id=record.id, source_ip=ip, next_=next_)
    db.commit()
    db.refresh(record)
    return _ownership(record)


@router.patch("/ownership/{ownership_id}", response_model=OwnershipResponse)
def update_ownership(ownership_id: int, payload: OwnershipUpdate, request: Request, db: Session = Depends(get_db), actor: ActorContext = Depends(require_admin)):
    ip = _ip(request)
    record = db.get(OwnershipMap, ownership_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Ownership record not found.")
    prev = _snap(record, ['entity_type', 'entity_ref', 'team_id', 'owner_name', 'owner_role'])
    if payload.team_id is not None and db.get(Team, payload.team_id) is None:
        raise HTTPException(status_code=422, detail=f"team_id {payload.team_id} does not exist.")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(record, field, value)
    next_ = _snap(record, ['entity_type', 'entity_ref', 'team_id', 'owner_name', 'owner_role'])
    _audit(db, actor=actor, action="OWNERSHIP_UPDATED", entity_type="ownership", entity_id=ownership_id, source_ip=ip, prev=prev, next_=next_)
    db.commit()
    db.refresh(record)
    return _ownership(record)


@router.delete("/ownership/{ownership_id}", status_code=204)
def delete_ownership(ownership_id: int, db: Session = Depends(get_db), actor: ActorContext = Depends(require_admin)):
    record = db.get(OwnershipMap, ownership_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Ownership record not found.")
    db.delete(record)
    db.commit()


# ---------------------------------------------------------------------------
# Workflow Rules
# ---------------------------------------------------------------------------

@router.get("/workflow-rules", response_model=list[WorkflowRuleResponse])
def list_workflow_rules(db: Session = Depends(get_db)):
    return [_rule(r) for r in db.scalars(select(WorkflowRule).order_by(desc(WorkflowRule.created_at))).all()]


def _validate_workflow_rule(payload_trigger: str, condition: dict, action: Any) -> None:
    if payload_trigger not in _VALID_TRIGGER_TYPES:
        raise HTTPException(status_code=422, detail=f"trigger_type must be one of {sorted(_VALID_TRIGGER_TYPES)}.")
    if not isinstance(condition, dict):
        raise HTTPException(status_code=422, detail="condition must be a JSON object.")
    action_obj = action if isinstance(action, dict) else (action[0] if isinstance(action, list) and action else {})
    if not isinstance(action_obj, dict) or "type" not in action_obj:
        raise HTTPException(status_code=422, detail="action (or first element) must be an object with a 'type' key.")


@router.post("/workflow-rules", response_model=WorkflowRuleResponse)
def create_workflow_rule(payload: WorkflowRuleCreate, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)):
    _validate_workflow_rule(payload.trigger_type, payload.condition, payload.action)
    if db.scalar(select(WorkflowRule).where(WorkflowRule.name == payload.name)):
        raise HTTPException(status_code=409, detail=f"Workflow rule name '{payload.name}' already exists.")
    record = WorkflowRule(name=payload.name, trigger_type=payload.trigger_type, condition_json=_jd(payload.condition), action_json=_jd(payload.action), enabled=payload.enabled, schedule_interval_minutes=payload.schedule_interval_minutes, domain=payload.domain.upper())
    db.add(record)
    db.commit()
    db.refresh(record)
    return _rule(record)


@router.patch("/workflow-rules/{rule_id}", response_model=WorkflowRuleResponse)
def update_workflow_rule(rule_id: int, payload: WorkflowRuleUpdate, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)):
    record = db.get(WorkflowRule, rule_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Rule not found.")
    data = payload.model_dump(exclude_none=True)
    trigger = data.get("trigger_type", record.trigger_type)
    condition = data.get("condition", _j(record.condition_json, {}))
    action = data.get("action", _j(record.action_json, {}))
    _validate_workflow_rule(trigger, condition, action)
    if "condition" in data:
        record.condition_json = _jd(data.pop("condition"))
    if "action" in data:
        record.action_json = _jd(data.pop("action"))
    for field, value in data.items():
        setattr(record, field, value)
    db.add(record)
    db.commit()
    db.refresh(record)
    return _rule(record)


@router.delete("/workflow-rules/{rule_id}", status_code=204)
def disable_workflow_rule(rule_id: int, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)):
    record = db.get(WorkflowRule, rule_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Rule not found.")
    record.enabled = False
    db.add(record)
    db.commit()


class RuleEvalResponse(BaseModel):
    rule_id: int
    results: list[dict]


@router.post("/workflow-rules/{rule_id}/evaluate", response_model=RuleEvalResponse)
def evaluate_workflow_rule(rule_id: int, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)):
    record = db.get(WorkflowRule, rule_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Rule not found.")
    try:
        from services.workflow_engine import evaluate_single_rule_forced
        results = evaluate_single_rule_forced(db, record)
    except Exception:
        results = [{"status": "skipped", "reason": "workflow engine unavailable"}]
    return RuleEvalResponse(rule_id=rule_id, results=results)


@router.get("/workflow-rule-executions")
def list_workflow_rule_executions(db: Session = Depends(get_db)):
    from services.workflow_engine import list_executions
    return list_executions(db)


# ---------------------------------------------------------------------------
# KPI Mappings
# ---------------------------------------------------------------------------

@router.get("/kpi-mappings", response_model=list[KpiMappingResponse])
def list_kpi_mappings(db: Session = Depends(get_db)):
    return [_kpi(r) for r in db.scalars(select(KpiMapping).order_by(desc(KpiMapping.created_at))).all()]


@router.post("/kpi-mappings", response_model=KpiMappingResponse)
def create_kpi_mapping(payload: KpiMappingCreate, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)):
    if payload.initiative_id is not None and db.get(Initiative, payload.initiative_id) is None:
        raise HTTPException(status_code=422, detail=f"initiative_id {payload.initiative_id} does not exist.")
    record = KpiMapping(kpi_name=payload.kpi_name, domain=payload.domain, initiative_id=payload.initiative_id, owner_role=payload.owner_role, target_value=payload.target_value, unit=payload.unit)
    db.add(record)
    db.commit()
    db.refresh(record)
    return _kpi(record)


@router.patch("/kpi-mappings/{kpi_id}", response_model=KpiMappingResponse)
def update_kpi_mapping(kpi_id: int, payload: KpiMappingUpdate, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)):
    record = db.get(KpiMapping, kpi_id)
    if record is None:
        raise HTTPException(status_code=404, detail="KPI mapping not found.")
    if payload.initiative_id is not None and db.get(Initiative, payload.initiative_id) is None:
        raise HTTPException(status_code=422, detail=f"initiative_id {payload.initiative_id} does not exist.")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(record, field, value)
    db.add(record)
    db.commit()
    db.refresh(record)
    return _kpi(record)


@router.delete("/kpi-mappings/{kpi_id}", status_code=204)
def delete_kpi_mapping(kpi_id: int, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)):
    record = db.get(KpiMapping, kpi_id)
    if record is None:
        raise HTTPException(status_code=404, detail="KPI mapping not found.")
    db.delete(record)
    db.commit()


# ---------------------------------------------------------------------------
# Integration Config (Connectors)
# ---------------------------------------------------------------------------

@router.get("/integrations", response_model=list[ConnectorResponse])
def list_integrations(db: Session = Depends(get_db)):
    return [_connector(r) for r in db.scalars(select(ConnectorState).order_by(ConnectorState.name)).all()]


@router.patch("/integrations/{name}", response_model=ConnectorResponse)
def update_integration(name: str, payload: ConnectorUpdate, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)):
    if name not in available_connectors():
        raise HTTPException(status_code=422, detail=f"Unknown connector '{name}'. Available: {sorted(available_connectors())}.")
    record = db.scalar(select(ConnectorState).where(ConnectorState.name == name))
    if record is None:
        raise HTTPException(status_code=404, detail="Integration not found.")
    if payload.display_name is not None:
        record.display_name = payload.display_name
    if payload.schedule_interval_minutes is not None:
        record.schedule_interval_minutes = payload.schedule_interval_minutes
    if payload.status is not None:
        record.status = payload.status
    if payload.config is not None:
        record.config_json = _jd(payload.config)
    db.add(record)
    db.commit()
    db.refresh(record)
    return _connector(record)


@router.delete("/integrations/{name}", status_code=204)
def disable_integration(name: str, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)):
    if name not in available_connectors():
        raise HTTPException(status_code=422, detail=f"Unknown connector '{name}'. Available: {sorted(available_connectors())}.")
    record = db.scalar(select(ConnectorState).where(ConnectorState.name == name))
    if record is None:
        raise HTTPException(status_code=404, detail="Integration not found.")
    record.status = "disabled"
    db.add(record)
    db.commit()


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

@router.get("/tasks", response_model=list[TaskResponse])
def list_tasks(status: str | None = None, domain: str | None = None, db: Session = Depends(get_db)):
    query = select(TaskItem).order_by(desc(TaskItem.created_at))
    if status:
        query = query.where(TaskItem.status == status.upper())
    if domain:
        query = query.where(TaskItem.domain == domain.upper())
    return [_task(r) for r in db.scalars(query).all()]


def _validate_task(title: str, description: str, priority: str, initiative_id: int | None, run_id: int | None, assigned_team_id: int | None, db: Session) -> None:
    if not title or not title.strip():
        raise HTTPException(status_code=422, detail="Task title must not be empty.")
    if len(title) > _TASK_TITLE_MAX:
        raise HTTPException(status_code=422, detail=f"Task title exceeds {_TASK_TITLE_MAX} characters.")
    if len(description) > _TASK_DESC_MAX:
        raise HTTPException(status_code=422, detail=f"Task description exceeds {_TASK_DESC_MAX} characters.")
    if priority.upper() not in _VALID_TASK_PRIORITIES:
        raise HTTPException(status_code=422, detail=f"priority must be one of {sorted(_VALID_TASK_PRIORITIES)}.")
    if initiative_id is not None and db.get(Initiative, initiative_id) is None:
        raise HTTPException(status_code=422, detail=f"initiative_id {initiative_id} does not exist.")
    if run_id is not None and db.get(AnalysisRun, run_id) is None:
        raise HTTPException(status_code=422, detail=f"run_id {run_id} does not exist.")
    if assigned_team_id is not None and db.get(Team, assigned_team_id) is None:
        raise HTTPException(status_code=422, detail=f"assigned_team_id {assigned_team_id} does not exist.")


@router.post("/tasks", response_model=TaskResponse)
def create_task(payload: TaskCreate, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)):
    _validate_task(payload.title, payload.description, payload.priority, payload.initiative_id, None, payload.assigned_team_id, db)
    record = TaskItem(title=payload.title, description=payload.description, priority=payload.priority.upper(), domain=payload.domain.upper(), assigned_team_id=payload.assigned_team_id, assigned_owner=payload.assigned_owner, initiative_id=payload.initiative_id, due_at=payload.due_at)
    db.add(record)
    db.commit()
    db.refresh(record)
    return _task(record)


@router.patch("/tasks/{task_id}", response_model=TaskResponse)
def update_task(task_id: int, payload: TaskUpdate, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)):
    record = db.get(TaskItem, task_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    data = payload.model_dump(exclude_none=True)
    title = data.get("title", record.title)
    description = data.get("description", record.description)
    priority = data.get("priority", record.priority)
    initiative_id = data.get("initiative_id", record.initiative_id)
    assigned_team_id = data.get("assigned_team_id", record.assigned_team_id)
    _validate_task(title, description, priority, initiative_id, None, assigned_team_id, db)
    if "status" in data:
        data["status"] = data["status"].upper()
        if data["status"] == "COMPLETED" and record.completed_at is None:
            record.completed_at = datetime.now(timezone.utc)
    for field, value in data.items():
        setattr(record, field, value)
    db.add(record)
    db.commit()
    db.refresh(record)
    return _task(record)


@router.delete("/tasks/{task_id}", status_code=204)
def archive_task(task_id: int, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)):
    record = db.get(TaskItem, task_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    record.status = "ARCHIVED"
    db.add(record)
    db.commit()
