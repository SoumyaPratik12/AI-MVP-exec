"""api/routes/graph.py — Entity cross-links and dependency graph endpoints."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from auth.jwt_auth import ActorContext, require_write, resolve_actor
from db.database import SessionLocal
from db.models import AuditLog, EntityLink, Initiative, KpiMapping, Outcome, TaskItem

router = APIRouter(prefix="/graph", tags=["graph"])

_VALID_ENTITY_TYPES = {"initiative", "task", "kpi", "outcome", "recommendation", "run"}
_VALID_LINK_TYPES = {
    "initiative_task", "initiative_kpi", "initiative_outcome",
    "task_kpi", "task_outcome", "kpi_outcome",
    "depends_on", "blocks", "related_to", "produces", "tracks",
}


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


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class LinkCreate(BaseModel):
    source_type: str
    source_id: int
    target_type: str
    target_id: int
    link_type: str
    metadata: dict = {}


class LinkResponse(BaseModel):
    id: int
    created_at: datetime
    source_type: str
    source_id: int
    target_type: str
    target_id: int
    link_type: str
    metadata: dict
    created_by: str


class GraphResponse(BaseModel):
    nodes: list[dict]
    edges: list[dict]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _serialize_link(r: EntityLink) -> LinkResponse:
    return LinkResponse(
        id=r.id, created_at=r.created_at,
        source_type=r.source_type, source_id=r.source_id,
        target_type=r.target_type, target_id=r.target_id,
        link_type=r.link_type, metadata=_j(r.metadata_json, {}),
        created_by=r.created_by,
    )


def _entity_label(db: Session, entity_type: str, entity_id: int) -> str:
    """Fetch a human-readable label for a node."""
    try:
        if entity_type == "initiative":
            obj = db.get(Initiative, entity_id)
            return obj.title if obj else f"initiative#{entity_id}"
        if entity_type == "task":
            obj = db.get(TaskItem, entity_id)
            return obj.title if obj else f"task#{entity_id}"
        if entity_type == "kpi":
            obj = db.get(KpiMapping, entity_id)
            return obj.kpi_name if obj else f"kpi#{entity_id}"
        if entity_type == "outcome":
            obj = db.get(Outcome, entity_id)
            return obj.metric_name if obj else f"outcome#{entity_id}"
    except Exception:
        pass
    return f"{entity_type}#{entity_id}"


def _entity_status(db: Session, entity_type: str, entity_id: int) -> str | None:
    try:
        if entity_type == "initiative":
            obj = db.get(Initiative, entity_id)
            return obj.status if obj else None
        if entity_type == "task":
            obj = db.get(TaskItem, entity_id)
            return obj.status if obj else None
        if entity_type == "outcome":
            obj = db.get(Outcome, entity_id)
            return obj.status if obj else None
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/links", response_model=LinkResponse)
def create_link(
    payload: LinkCreate,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_write),
) -> LinkResponse:
    if payload.source_type not in _VALID_ENTITY_TYPES:
        raise HTTPException(422, f"source_type must be one of {sorted(_VALID_ENTITY_TYPES)}")
    if payload.target_type not in _VALID_ENTITY_TYPES:
        raise HTTPException(422, f"target_type must be one of {sorted(_VALID_ENTITY_TYPES)}")
    if payload.link_type not in _VALID_LINK_TYPES:
        raise HTTPException(422, f"link_type must be one of {sorted(_VALID_LINK_TYPES)}")
    if payload.source_type == payload.target_type and payload.source_id == payload.target_id:
        raise HTTPException(422, "source and target cannot be the same entity")

    # Prevent duplicate links
    existing = db.scalar(
        select(EntityLink).where(
            and_(
                EntityLink.source_type == payload.source_type,
                EntityLink.source_id == payload.source_id,
                EntityLink.target_type == payload.target_type,
                EntityLink.target_id == payload.target_id,
                EntityLink.link_type == payload.link_type,
            )
        )
    )
    if existing:
        raise HTTPException(409, "Link already exists")

    record = EntityLink(
        source_type=payload.source_type, source_id=payload.source_id,
        target_type=payload.target_type, target_id=payload.target_id,
        link_type=payload.link_type,
        metadata_json=json.dumps(payload.metadata),
        created_by=actor.actor,
    )
    db.add(record)
    db.add(AuditLog(
        actor=actor.actor, actor_role=actor.role,
        action="ENTITY_LINK_CREATED", entity_type="entity_link", entity_id=None,
        details_json=json.dumps({
            "source": f"{payload.source_type}#{payload.source_id}",
            "target": f"{payload.target_type}#{payload.target_id}",
            "link_type": payload.link_type,
        }),
    ))
    db.commit()
    db.refresh(record)
    return _serialize_link(record)


@router.get("/links", response_model=list[LinkResponse])
def list_links(
    entity_type: str | None = None,
    entity_id: int | None = None,
    link_type: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(resolve_actor),
) -> list[LinkResponse]:
    query = select(EntityLink)
    if entity_type and entity_id is not None:
        query = query.where(
            or_(
                and_(EntityLink.source_type == entity_type, EntityLink.source_id == entity_id),
                and_(EntityLink.target_type == entity_type, EntityLink.target_id == entity_id),
            )
        )
    elif entity_type:
        query = query.where(
            or_(EntityLink.source_type == entity_type, EntityLink.target_type == entity_type)
        )
    if link_type:
        query = query.where(EntityLink.link_type == link_type)
    query = query.order_by(EntityLink.created_at.desc()).limit(limit)
    return [_serialize_link(r) for r in db.scalars(query).all()]


@router.delete("/links/{link_id}", status_code=204)
def delete_link(
    link_id: int,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_write),
) -> Response:
    record = db.get(EntityLink, link_id)
    if record is None:
        raise HTTPException(404, "Link not found")
    db.delete(record)
    db.commit()
    return Response(status_code=204)


@router.get("/entity/{entity_type}/{entity_id}", response_model=GraphResponse)
def get_entity_graph(
    entity_type: str,
    entity_id: int,
    depth: int = Query(default=2, ge=1, le=4),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(resolve_actor),
) -> GraphResponse:
    """
    Return a subgraph of all entities reachable from the given entity
    within `depth` hops via EntityLink edges.
    """
    if entity_type not in _VALID_ENTITY_TYPES:
        raise HTTPException(422, f"entity_type must be one of {sorted(_VALID_ENTITY_TYPES)}")

    visited_nodes: set[tuple[str, int]] = set()
    nodes: list[dict] = []
    edges: list[dict] = []

    def _walk(etype: str, eid: int, remaining: int) -> None:
        key = (etype, eid)
        if key in visited_nodes:
            return
        visited_nodes.add(key)
        nodes.append({
            "id": eid, "type": etype,
            "label": _entity_label(db, etype, eid),
            "status": _entity_status(db, etype, eid),
        })
        if remaining == 0:
            return
        links = db.scalars(
            select(EntityLink).where(
                or_(
                    and_(EntityLink.source_type == etype, EntityLink.source_id == eid),
                    and_(EntityLink.target_type == etype, EntityLink.target_id == eid),
                )
            )
        ).all()
        for link in links:
            edge_key = (link.source_type, link.source_id, link.target_type, link.target_id, link.link_type)
            edge_dict = {
                "link_id": link.id,
                "from_type": link.source_type, "from_id": link.source_id,
                "to_type": link.target_type, "to_id": link.target_id,
                "link_type": link.link_type,
            }
            if edge_dict not in edges:
                edges.append(edge_dict)
            # Walk the other end
            if link.source_type == etype and link.source_id == eid:
                _walk(link.target_type, link.target_id, remaining - 1)
            else:
                _walk(link.source_type, link.source_id, remaining - 1)

    _walk(entity_type, entity_id, depth)
    return GraphResponse(nodes=nodes, edges=edges)


@router.get("/initiative/{initiative_id}/full", response_model=GraphResponse)
def get_initiative_full_graph(
    initiative_id: int,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(resolve_actor),
) -> GraphResponse:
    """
    Convenience endpoint: return the full cross-link graph for an initiative
    including its tasks, KPIs, and outcomes — both via EntityLink and via
    FK relationships on the models themselves.
    """
    initiative = db.get(Initiative, initiative_id)
    if initiative is None:
        raise HTTPException(404, "Initiative not found")

    nodes: list[dict] = [{"id": initiative_id, "type": "initiative",
                           "label": initiative.title, "status": initiative.status}]
    edges: list[dict] = []
    seen: set[tuple[str, int]] = {("initiative", initiative_id)}

    # Tasks linked via FK
    tasks = db.scalars(select(TaskItem).where(TaskItem.initiative_id == initiative_id)).all()
    for t in tasks:
        if ("task", t.id) not in seen:
            seen.add(("task", t.id))
            nodes.append({"id": t.id, "type": "task", "label": t.title,
                          "status": t.status, "priority": t.priority, "blocked": t.blocked})
            edges.append({"from_type": "initiative", "from_id": initiative_id,
                          "to_type": "task", "to_id": t.id, "link_type": "initiative_task"})

    # KPIs linked via FK
    kpis = db.scalars(select(KpiMapping).where(KpiMapping.initiative_id == initiative_id)).all()
    for k in kpis:
        if ("kpi", k.id) not in seen:
            seen.add(("kpi", k.id))
            nodes.append({"id": k.id, "type": "kpi", "label": k.kpi_name,
                          "domain": k.domain, "target_value": k.target_value, "unit": k.unit})
            edges.append({"from_type": "initiative", "from_id": initiative_id,
                          "to_type": "kpi", "to_id": k.id, "link_type": "initiative_kpi"})

    # Outcomes linked via FK
    outcomes = db.scalars(select(Outcome).where(Outcome.initiative_id == initiative_id)).all()
    for o in outcomes:
        if ("outcome", o.id) not in seen:
            seen.add(("outcome", o.id))
            nodes.append({"id": o.id, "type": "outcome", "label": o.metric_name,
                          "status": o.status, "current_value": o.current_value,
                          "target_value": o.target_value, "unit": o.unit})
            edges.append({"from_type": "initiative", "from_id": initiative_id,
                          "to_type": "outcome", "to_id": o.id, "link_type": "initiative_outcome"})

    # Additional EntityLink edges
    entity_links = db.scalars(
        select(EntityLink).where(
            or_(
                and_(EntityLink.source_type == "initiative", EntityLink.source_id == initiative_id),
                and_(EntityLink.target_type == "initiative", EntityLink.target_id == initiative_id),
            )
        )
    ).all()
    for link in entity_links:
        edge = {"link_id": link.id, "from_type": link.source_type, "from_id": link.source_id,
                "to_type": link.target_type, "to_id": link.target_id, "link_type": link.link_type}
        if edge not in edges:
            edges.append(edge)

    return GraphResponse(nodes=nodes, edges=edges)


@router.get("/task/{task_id}/dependencies", response_model=GraphResponse)
def get_task_dependency_graph(
    task_id: int,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(resolve_actor),
) -> GraphResponse:
    """Return the dependency sub-graph for a task (via dependencies_json)."""
    from services.task_lifecycle import get_task_dependency_graph
    graph = get_task_dependency_graph(db, task_id)
    if not graph["nodes"]:
        raise HTTPException(404, "Task not found")
    return GraphResponse(nodes=graph["nodes"], edges=graph["edges"])
