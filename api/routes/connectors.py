"""api/routes/connectors.py — /connectors/* and /ingested-signals endpoints."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from auth.jwt_auth import ActorContext, require_write, resolve_actor
from db.database import SessionLocal
from db.models import AuditLog, ConnectorState, IngestedSignal
from services.ingestion import run_connector_sync

router = APIRouter(tags=["connectors"])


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


class ConnectorResponse(BaseModel):
    id: int
    name: str
    display_name: str
    source_type: str
    status: str
    schedule_interval_minutes: int
    last_synced_at: datetime | None
    last_error: str | None
    config: dict[str, Any]
    reliability_score: float


class ConnectorSyncResponse(BaseModel):
    connector: ConnectorResponse
    signals_ingested: int
    error: str | None = None


class IngestedSignalResponse(BaseModel):
    id: int
    created_at: datetime
    connector_name: str
    signal_type: str
    domain: str
    source_type: str
    entity_ref: str | None
    severity: str
    signal_timestamp: datetime | None
    summary: str
    raw_metadata: dict[str, Any]


def _serialize_connector(record: ConnectorState) -> ConnectorResponse:
    return ConnectorResponse(
        id=record.id, name=record.name, display_name=record.display_name,
        source_type=record.source_type, status=record.status,
        schedule_interval_minutes=record.schedule_interval_minutes,
        last_synced_at=record.last_synced_at, last_error=record.last_error,
        config=_load_json(record.config_json, {}),
        reliability_score=getattr(record, "reliability_score", 1.0),
    )


def _serialize_signal(record: IngestedSignal) -> IngestedSignalResponse:
    return IngestedSignalResponse(
        id=record.id, created_at=record.created_at, connector_name=record.connector_name,
        signal_type=record.signal_type, domain=record.domain, source_type=record.source_type,
        entity_ref=record.entity_ref, severity=record.severity,
        signal_timestamp=record.signal_timestamp, summary=record.summary,
        raw_metadata=_load_json(record.raw_metadata_json, {}),
    )


@router.get("/connectors", response_model=list[ConnectorResponse])
def list_connectors(db: Session = Depends(get_db), actor: ActorContext = Depends(resolve_actor)) -> list[ConnectorResponse]:
    return [_serialize_connector(r) for r in db.scalars(select(ConnectorState).order_by(ConnectorState.name)).all()]


@router.post("/connectors/{connector_name}/sync", response_model=ConnectorSyncResponse)
def sync_connector(connector_name: str, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)) -> ConnectorSyncResponse:
    record = db.scalar(select(ConnectorState).where(ConnectorState.name == connector_name))
    if record is None:
        raise HTTPException(status_code=404, detail="Connector not found.")
    signal_count, error = run_connector_sync(db, connector_name)
    db.refresh(record)
    db.add(AuditLog(actor=actor.actor, actor_role=actor.role, action="CONNECTOR_SYNC_TRIGGERED", entity_type="connector", entity_id=record.id, status="success", details_json=json.dumps({"name": record.name, "signals_ingested": signal_count, "error": error}, default=_json_default)))
    db.commit()
    return ConnectorSyncResponse(connector=_serialize_connector(record), signals_ingested=signal_count, error=error)


@router.get("/ingested-signals", response_model=list[IngestedSignalResponse])
def list_ingested_signals(connector_name: str | None = None, domain: str | None = None, severity: str | None = None, limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db), actor: ActorContext = Depends(resolve_actor)) -> list[IngestedSignalResponse]:
    query = select(IngestedSignal).order_by(desc(IngestedSignal.created_at)).limit(limit)
    if connector_name:
        query = query.where(IngestedSignal.connector_name == connector_name)
    if domain:
        query = query.where(IngestedSignal.domain == domain)
    if severity:
        query = query.where(IngestedSignal.severity == severity)
    return [_serialize_signal(r) for r in db.scalars(query).all()]
