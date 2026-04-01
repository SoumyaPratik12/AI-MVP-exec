"""api/routes/runs.py — All /runs/* endpoints."""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth.jwt_auth import ActorContext, require_write
from config.settings import (
    ALLOWED_UPLOAD_CONTENT_TYPES, MAX_UPLOAD_SIZE_BYTES,
    MOCK_MODE, OPENAI_MODEL, PRODUCT_METRICS_PATH,
    SYSTEM_METRICS_PATH, UPLOAD_DIR,
)
from db.database import SessionLocal
from db.models import AnalysisRun, AuditLog, Initiative
from orchestrator.decision_engine import STRATEGY_PROFILES
from services.alerts import send_run_digest
from services.decision_runner import execute_decision_run

from api.routes._run_helpers import (
    _build_contextual_decision, _build_final_decision,
    _create_primary_initiative_for_run, _ensure_ceo_review, _ensure_execution,
    _get_execution_fields, _get_review_fields, _json_default, _load_json,
    _persist_run, _serialize_run, _update_record_decision,
    ApprovalRequest, ContextualRunRequest, ExecuteRequest,
    OverrideRequest, RunDetailResponse, RunExecutionRequest,
    RunExecutionResponse, RunSummaryResponse, RunUpdateResponse,
)

router = APIRouter(prefix="/runs", tags=["runs"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _resolve_strategy_profile(profile: str | None) -> str:
    return profile if profile in STRATEGY_PROFILES else "balanced"


def _record_audit(db: Session, *, actor: str, actor_role: str, action: str, entity_type: str, entity_id: int | None, run_id: int | None = None, details: dict | None = None) -> None:
    db.add(AuditLog(actor=actor, actor_role=actor_role, action=action, entity_type=entity_type, entity_id=entity_id, run_id=run_id, status="success", details_json=json.dumps(details or {}, default=_json_default)))
    db.commit()


def _validate_upload(upload: UploadFile) -> None:
    if not (upload.filename or "").strip().lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv uploads are supported.")
    ct = (upload.content_type or "").strip().lower()
    if ct and ct not in ALLOWED_UPLOAD_CONTENT_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported upload content type.")
    upload.file.seek(0, 2)
    size = upload.file.tell()
    upload.file.seek(0)
    if size > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(status_code=413, detail=f"Upload too large. Max {MAX_UPLOAD_SIZE_BYTES} bytes.")


def _save_upload(upload: UploadFile, dest: Path) -> None:
    _validate_upload(upload)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("wb") as f:
        shutil.copyfileobj(upload.file, f)


@router.post("/execute", response_model=RunExecutionResponse)
def execute_default_run(payload: RunExecutionRequest, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)) -> RunExecutionResponse:
    strategy_profile = _resolve_strategy_profile(payload.strategy_profile)
    run_result = execute_decision_run(system_metrics_path=SYSTEM_METRICS_PATH, product_metrics_path=PRODUCT_METRICS_PATH, mock_mode=payload.mock_mode, save_artifact=payload.save_artifact, strategy_profile=strategy_profile)
    record = _persist_run(db, run_result.decision, run_result.system_insights, run_result.product_insights, source_type="default", mock_mode=run_result.mock_mode, system_metrics_path=run_result.system_metrics_path, product_metrics_path=run_result.product_metrics_path, artifact_path=run_result.artifact_path, llm_provider=run_result.decision["metadata"]["llm_provider"], model=run_result.decision["metadata"]["model"])
    _record_audit(db, actor=actor.actor, actor_role=actor.role, action="RUN_EXECUTED", entity_type="analysis_run", entity_id=record.id, run_id=record.id, details={"source_type": "default", "mock_mode": run_result.mock_mode, "strategy_profile": strategy_profile})
    send_run_digest(record.id, run_result.decision.get("reports", {}).get("prioritization_matrix", []), strategy_profile)
    return RunExecutionResponse(run=_serialize_run(record))


@router.post("/contextual", response_model=RunExecutionResponse)
def execute_contextual_run(payload: ContextualRunRequest, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)) -> RunExecutionResponse:
    decision, system_insights, product_insights, active_mock_mode = _build_contextual_decision(payload, db)
    record = _persist_run(db, decision, system_insights, product_insights, source_type="contextual", mock_mode=active_mock_mode, system_metrics_path=SYSTEM_METRICS_PATH, product_metrics_path=PRODUCT_METRICS_PATH, artifact_path=None, llm_provider=decision["metadata"]["llm_provider"], model=decision["metadata"]["model"])
    _record_audit(db, actor=actor.actor, actor_role=actor.role, action="RUN_EXECUTED_CONTEXTUAL", entity_type="analysis_run", entity_id=record.id, run_id=record.id, details={"source_type": "contextual", "mock_mode": active_mock_mode, "strategy_profile": decision["metadata"]["strategy_profile"]})
    return RunExecutionResponse(run=_serialize_run(record), message="Contextual run generated and pending CEO approval.")


@router.post("/upload", response_model=RunExecutionResponse)
def execute_uploaded_run(system_metrics: UploadFile = File(...), product_metrics: UploadFile = File(...), mock_mode: bool | None = Form(default=None), save_artifact: bool = Form(default=True), strategy_profile: str = Form(default="balanced"), db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)) -> RunExecutionResponse:
    upload_root = Path(UPLOAD_DIR)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    sys_path = upload_root / f"{ts}_system_{Path(system_metrics.filename or 'system.csv').name}"
    prod_path = upload_root / f"{ts}_product_{Path(product_metrics.filename or 'product.csv').name}"
    _save_upload(system_metrics, sys_path)
    _save_upload(product_metrics, prod_path)
    strategy_profile = _resolve_strategy_profile(strategy_profile)
    run_result = execute_decision_run(system_metrics_path=str(sys_path), product_metrics_path=str(prod_path), mock_mode=mock_mode, save_artifact=save_artifact, strategy_profile=strategy_profile)
    record = _persist_run(db, run_result.decision, run_result.system_insights, run_result.product_insights, source_type="upload", mock_mode=run_result.mock_mode, system_metrics_path=run_result.system_metrics_path, product_metrics_path=run_result.product_metrics_path, artifact_path=run_result.artifact_path, llm_provider=run_result.decision["metadata"]["llm_provider"], model=run_result.decision["metadata"]["model"])
    _record_audit(db, actor=actor.actor, actor_role=actor.role, action="RUN_EXECUTED_UPLOAD", entity_type="analysis_run", entity_id=record.id, run_id=record.id, details={"source_type": "upload", "mock_mode": run_result.mock_mode, "strategy_profile": strategy_profile})
    return RunExecutionResponse(run=_serialize_run(record), message="Uploaded run generated and pending CEO approval.")


@router.get("", response_model=list[RunSummaryResponse])
def list_runs(limit: int = 20, db: Session = Depends(get_db)) -> list[RunSummaryResponse]:
    from sqlalchemy import desc
    records = list(db.scalars(select(AnalysisRun).order_by(desc(AnalysisRun.created_at)).limit(max(1, min(limit, 100)))).all())
    items = []
    for record in records:
        decision = _load_json(record.decision_json, {})
        metadata = decision.get("metadata", {})
        approved_by, approved_at, _ = _get_review_fields(decision)
        executed_by, executed_at, _ = _get_execution_fields(decision)
        items.append(RunSummaryResponse(id=record.id, created_at=record.created_at, source_type=record.source_type, status=record.status, mock_mode=record.mock_mode, llm_provider=record.llm_provider, model=record.model, suggested_priority=decision.get("suggested_priority", record.priority), strategy_profile=decision.get("strategy_profile") or metadata.get("strategy_profile"), artifact_path=record.artifact_path, approved_by=approved_by, approved_at=approved_at, executed_by=executed_by, executed_at=executed_at))
    return items


@router.get("/{run_id}", response_model=RunDetailResponse)
def get_run(run_id: int, db: Session = Depends(get_db)) -> RunDetailResponse:
    record = db.get(AnalysisRun, run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    return _serialize_run(record)


@router.get("/{run_id}/reports")
def get_run_reports(run_id: int, db: Session = Depends(get_db)) -> dict:
    record = db.get(AnalysisRun, run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    return _load_json(record.decision_json, {}).get("reports", {})


@router.post("/{run_id}/approve", response_model=RunUpdateResponse)
def approve_run(run_id: int, payload: ApprovalRequest, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)) -> RunUpdateResponse:
    record = db.get(AnalysisRun, run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    if record.status not in {"PENDING_CEO_APPROVAL", "REJECTED", "completed"}:
        raise HTTPException(status_code=409, detail=f"Run cannot be approved from status '{record.status}'.")
    decision = _load_json(record.decision_json, {})
    decision["status"] = "APPROVED"
    decision["final_decision"] = _build_final_decision(decision["recommended_decision"], "approved_recommendation", decision.get("suggested_priority"))
    ceo = _ensure_ceo_review(decision)
    ceo.update({"approved_by": payload.approved_by or actor.actor, "approved_at": datetime.now(timezone.utc).isoformat(), "approval_notes": payload.notes, "selected_action": "APPROVE_RECOMMENDATION"})
    record = _update_record_decision(db, record, decision)
    initiative = _create_primary_initiative_for_run(db, run_id, actor)
    _record_audit(db, actor=actor.actor, actor_role=actor.role, action="RUN_APPROVED", entity_type="analysis_run", entity_id=record.id, run_id=record.id, details={"selected_priority": decision.get("suggested_priority"), "initiative_id": initiative.id if initiative else None})
    return RunUpdateResponse(run=_serialize_run(record), message="Run approved by CEO.")


@router.post("/{run_id}/reject", response_model=RunUpdateResponse)
def reject_run(run_id: int, payload: ApprovalRequest, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)) -> RunUpdateResponse:
    record = db.get(AnalysisRun, run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    if record.status == "EXECUTED":
        raise HTTPException(status_code=409, detail="Executed runs cannot be rejected.")
    decision = _load_json(record.decision_json, {})
    decision["status"] = "REJECTED"
    decision["final_decision"] = None
    ceo = _ensure_ceo_review(decision)
    ceo.update({"approved_by": payload.approved_by or actor.actor, "approved_at": datetime.now(timezone.utc).isoformat(), "approval_notes": payload.notes, "selected_action": "REJECT_RECOMMENDATION"})
    record = _update_record_decision(db, record, decision)
    _record_audit(db, actor=actor.actor, actor_role=actor.role, action="RUN_REJECTED", entity_type="analysis_run", entity_id=record.id, run_id=record.id, details={"notes": payload.notes})
    return RunUpdateResponse(run=_serialize_run(record), message="Run rejected by CEO.")


@router.post("/{run_id}/override", response_model=RunUpdateResponse)
def override_run(run_id: int, payload: OverrideRequest, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)) -> RunUpdateResponse:
    record = db.get(AnalysisRun, run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    if record.status == "EXECUTED":
        raise HTTPException(status_code=409, detail="Executed runs cannot be overridden.")
    decision = _load_json(record.decision_json, {})
    decision["status"] = "APPROVED"
    decision["suggested_priority"] = payload.final_priority or decision.get("suggested_priority")
    decision["final_decision"] = _build_final_decision(payload.final_decision, "override", decision.get("suggested_priority"))
    ceo = _ensure_ceo_review(decision)
    ceo.update({"approved_by": payload.approved_by or actor.actor, "approved_at": datetime.now(timezone.utc).isoformat(), "approval_notes": payload.notes, "selected_action": "OVERRIDE_RECOMMENDATION"})
    record = _update_record_decision(db, record, decision)
    initiative = _create_primary_initiative_for_run(db, run_id, actor, summary_override=payload.final_decision)
    _record_audit(db, actor=actor.actor, actor_role=actor.role, action="RUN_OVERRIDDEN", entity_type="analysis_run", entity_id=record.id, run_id=record.id, details={"final_priority": payload.final_priority, "initiative_id": initiative.id if initiative else None})
    return RunUpdateResponse(run=_serialize_run(record), message="Run overridden by CEO.")


@router.post("/{run_id}/execute", response_model=RunUpdateResponse)
def execute_run(run_id: int, payload: ExecuteRequest, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)) -> RunUpdateResponse:
    record = db.get(AnalysisRun, run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    if record.status != "APPROVED":
        raise HTTPException(status_code=409, detail="Only approved runs can be executed.")
    decision = _load_json(record.decision_json, {})
    decision["status"] = "EXECUTED"
    execution = _ensure_execution(decision)
    execution.update({"executed_by": payload.executed_by or actor.actor, "executed_at": datetime.now(timezone.utc).isoformat(), "execution_notes": payload.notes})
    record = _update_record_decision(db, record, decision)
    initiative = db.scalar(select(Initiative).where(Initiative.run_id == run_id).order_by(Initiative.id).limit(1))
    if initiative is not None:
        initiative.status = "EXECUTED"
        initiative.executed_by = payload.executed_by or actor.actor
        initiative.executed_at = datetime.now(timezone.utc)
        if payload.notes:
            initiative.execution_notes = payload.notes
        db.add(initiative)
        db.commit()
    _record_audit(db, actor=actor.actor, actor_role=actor.role, action="RUN_MARKED_EXECUTED", entity_type="analysis_run", entity_id=record.id, run_id=record.id, details={"notes": payload.notes})
    return RunUpdateResponse(run=_serialize_run(record), message="Approved run marked as executed.")
