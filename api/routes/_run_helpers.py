"""api/routes/_run_helpers.py — Shared serializers, schemas, and helpers for run routes."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from db.models import AnalysisRun, Initiative, InnovationOpportunity, KnowledgeChunk, KnowledgeDocument, Recommendation, Requirement


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------
class RunExecutionRequest(BaseModel):
    mock_mode: bool | None = None
    save_artifact: bool = True
    strategy_profile: str = "balanced"


class CPOInputBundle(BaseModel):
    support_tickets: list[str] = Field(default_factory=list)
    surveys: list[str] = Field(default_factory=list)
    interviews: list[str] = Field(default_factory=list)
    user_feedback: list[str] = Field(default_factory=list)
    product_analytics: list[str] = Field(default_factory=list)
    funnels: list[str] = Field(default_factory=list)
    retention_churn_metrics: list[str] = Field(default_factory=list)
    revenue_insights: list[str] = Field(default_factory=list)
    competitor_observations: list[str] = Field(default_factory=list)
    stakeholder_notes: list[str] = Field(default_factory=list)


class CTOInputBundle(BaseModel):
    observability_metrics: list[str] = Field(default_factory=list)
    logs: list[str] = Field(default_factory=list)
    incident_reports: list[str] = Field(default_factory=list)
    cicd_data: list[str] = Field(default_factory=list)
    cloud_metrics: list[str] = Field(default_factory=list)
    latency_error_trends: list[str] = Field(default_factory=list)
    api_db_performance: list[str] = Field(default_factory=list)
    cloud_cost_reports: list[str] = Field(default_factory=list)
    vulnerability_reports: list[str] = Field(default_factory=list)
    engineering_constraints: list[str] = Field(default_factory=list)


class ContextualRunRequest(BaseModel):
    mock_mode: bool | None = None
    save_artifact: bool = True
    knowledge_query: str | None = None
    knowledge_limit: int = 5
    strategy_profile: str = "balanced"
    cpo_inputs: CPOInputBundle = Field(default_factory=CPOInputBundle)
    cto_inputs: CTOInputBundle = Field(default_factory=CTOInputBundle)


class RunSummaryResponse(BaseModel):
    id: int
    created_at: datetime
    source_type: str
    status: str
    mock_mode: bool
    llm_provider: str
    model: str | None
    suggested_priority: str | None
    strategy_profile: str | None
    artifact_path: str | None
    approved_by: str | None = None
    approved_at: datetime | None = None
    executed_by: str | None = None
    executed_at: datetime | None = None


class RunDetailResponse(RunSummaryResponse):
    system_metrics_path: str
    product_metrics_path: str
    error_message: str | None
    approval_notes: str | None
    final_decision: dict[str, Any] | None
    executed_notes: str | None
    decision: dict[str, Any]
    system_insights: dict[str, Any]
    product_insights: dict[str, Any]


class RunExecutionResponse(BaseModel):
    run: RunDetailResponse
    message: str = Field(default="Run generated and pending CEO approval.")


class ApprovalRequest(BaseModel):
    approved_by: str | None = None
    notes: str | None = None


class OverrideRequest(ApprovalRequest):
    final_decision: str
    final_priority: str | None = None


class ExecuteRequest(BaseModel):
    executed_by: str | None = None
    notes: str | None = None


class RunUpdateResponse(BaseModel):
    run: RunDetailResponse
    message: str


# ---------------------------------------------------------------------------
# JSON helpers
# ---------------------------------------------------------------------------
def _json_default(value: Any):
    if hasattr(value, "item"):
        return value.item()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def _load_json(text: str, fallback: Any) -> Any:
    try:
        return json.loads(text)
    except Exception:
        return fallback


# ---------------------------------------------------------------------------
# Decision field extractors
# ---------------------------------------------------------------------------
def _get_review_fields(decision: dict[str, Any]) -> tuple[str | None, datetime | None, str | None]:
    ceo = decision.get("ceo_review") or {}
    approved_at = ceo.get("approved_at")
    return ceo.get("approved_by"), datetime.fromisoformat(approved_at) if approved_at else None, ceo.get("approval_notes")


def _get_execution_fields(decision: dict[str, Any]) -> tuple[str | None, datetime | None, str | None]:
    ex = decision.get("execution") or {}
    executed_at = ex.get("executed_at")
    return ex.get("executed_by"), datetime.fromisoformat(executed_at) if executed_at else None, ex.get("execution_notes")


def _build_final_decision(decision_text: str, decision_type: str, selected_priority: str | None) -> dict[str, Any]:
    return {"decision": decision_text, "decision_type": decision_type, "selected_priority": selected_priority}


def _ensure_ceo_review(decision: dict[str, Any]) -> dict[str, Any]:
    return decision.setdefault("ceo_review", {"approved_by": None, "approved_at": None, "approval_notes": None, "selected_action": None})


def _ensure_execution(decision: dict[str, Any]) -> dict[str, Any]:
    return decision.setdefault("execution", {"executed_by": None, "executed_at": None, "execution_notes": None})


# ---------------------------------------------------------------------------
# Serializers
# ---------------------------------------------------------------------------
def _serialize_run(record: AnalysisRun) -> RunDetailResponse:
    decision = _load_json(record.decision_json, {})
    metadata = decision.get("metadata", {})
    approved_by, approved_at, approval_notes = _get_review_fields(decision)
    executed_by, executed_at, executed_notes = _get_execution_fields(decision)
    return RunDetailResponse(
        id=record.id, created_at=record.created_at, source_type=record.source_type,
        status=record.status, mock_mode=record.mock_mode, llm_provider=record.llm_provider,
        model=record.model, suggested_priority=decision.get("suggested_priority") or record.priority,
        strategy_profile=decision.get("strategy_profile") or metadata.get("strategy_profile"),
        artifact_path=record.artifact_path, approved_by=approved_by, approved_at=approved_at,
        executed_by=executed_by, executed_at=executed_at,
        system_metrics_path=record.system_metrics_path, product_metrics_path=record.product_metrics_path,
        error_message=record.error_message, approval_notes=approval_notes,
        final_decision=decision.get("final_decision"), executed_notes=executed_notes,
        decision=decision, system_insights=_load_json(record.system_insights_json, {}),
        product_insights=_load_json(record.product_insights_json, {}),
    )


# ---------------------------------------------------------------------------
# DB write helpers
# ---------------------------------------------------------------------------
def _persist_run(
    db: Session, decision: dict[str, Any], system_insights: dict, product_insights: dict, *,
    source_type: str, mock_mode: bool, system_metrics_path: str, product_metrics_path: str,
    artifact_path: str | None, llm_provider: str, model: str | None,
) -> AnalysisRun:
    record = AnalysisRun(
        source_type=source_type, status=decision.get("status", "PENDING_CEO_APPROVAL"),
        mock_mode=mock_mode, llm_provider=llm_provider, model=model,
        priority=decision.get("suggested_priority"),
        system_metrics_path=system_metrics_path, product_metrics_path=product_metrics_path,
        artifact_path=artifact_path, error_message=None,
        decision_json=json.dumps(decision, default=_json_default),
        system_insights_json=json.dumps(system_insights, default=_json_default),
        product_insights_json=json.dumps(product_insights, default=_json_default),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    _persist_run_artifacts(db, record, decision)
    return record


def _persist_run_artifacts(db: Session, record: AnalysisRun, decision: dict[str, Any]) -> None:
    reports = decision.get("reports", {})
    recommendations = reports.get("prioritization_matrix", [])
    requirements = reports.get("requirement_drafts", [])
    innovations = reports.get("innovation_report", {}).get("opportunities", [])
    rec_by_title: dict[str, Recommendation] = {}
    for item in recommendations:
        rec = Recommendation(
            run_id=record.id, title=item.get("title", "Untitled"),
            category=item.get("decision_category") or item.get("type", "GENERAL").upper(),
            owner=item.get("owner", "EXECUTIVE"), priority=item.get("priority", "P2"),
            rank=item.get("rank", 999), status="RECOMMENDED",
            problem_statement=item.get("problem", ""), impact=item.get("impact", ""),
            recommendation_text=item.get("recommendation", ""),
            business_impact=item.get("business_impact", item.get("impact", "")),
            technical_impact=item.get("technical_impact", item.get("impact", "")),
            effort=item.get("effort", "M"), feasibility=float(item.get("feasibility", 0.0)),
            total_score=float(item.get("total_score", 0.0)),
            evidence_json=json.dumps(item.get("evidence", []), default=_json_default),
            score_breakdown_json=json.dumps(item.get("score_breakdown", {}), default=_json_default),
            citations_json=json.dumps(item.get("citations", []), default=_json_default),
        )
        db.add(rec)
        db.flush()
        rec_by_title[rec.title] = rec
    for item in requirements:
        linked = rec_by_title.get(item.get("title", ""))
        db.add(Requirement(
            run_id=record.id, recommendation_id=linked.id if linked else None,
            title=item.get("title", "Untitled"), type=item.get("type", "initiative"),
            status="DRAFT", problem_statement=item.get("problem_statement", item.get("problem", "")),
            impact=item.get("impact", ""),
            business_impact=item.get("business_impact", item.get("impact", "")),
            technical_impact=item.get("technical_impact", item.get("impact", "")),
            proposed_requirement=item.get("proposed_requirement", item.get("recommendation", "")),
            priority=item.get("priority", "P2"), effort=item.get("effort", "M"),
            feasibility=float(item.get("feasibility", 0.0)),
            kpi_success_metric=item.get("kpi_success_metric", item.get("kpi_success_measure", "")),
            owner_suggestion=item.get("owner_suggestion", item.get("owner", "EXECUTIVE")),
            evidence_json=json.dumps(item.get("evidence", []), default=_json_default),
            affected_entities_json=json.dumps(item.get("affected_users_systems", []), default=_json_default),
            dependencies_json=json.dumps(item.get("dependencies", []), default=_json_default),
            risks_json=json.dumps(item.get("risks", []), default=_json_default),
            implementation_notes=item.get("implementation_notes", ""),
        ))
    for item in innovations:
        db.add(InnovationOpportunity(
            run_id=record.id, title=item.get("title", "Untitled"),
            status="IDENTIFIED", priority=item.get("prioritization", "EXPLORE"),
            confidence_score=float(item.get("confidence_score", 0.0)),
            summary=item.get("opportunity_framing", item.get("signal_detection", "")),
            evidence_json=json.dumps(item.get("evidence", []), default=_json_default),
            validation_plan=item.get("validation", ""),
            recommendation=item.get("solution_suggestion", ""),
            cluster_id=item.get("cluster_id"),
            signal_ids_json=json.dumps(item.get("signal_ids_json", []), default=_json_default),
        ))
    db.commit()


def _update_record_decision(db: Session, record: AnalysisRun, decision: dict[str, Any]) -> AnalysisRun:
    record.status = decision.get("status", record.status)
    record.priority = decision.get("suggested_priority", record.priority)
    record.decision_json = json.dumps(decision, default=_json_default)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def _create_primary_initiative_for_run(db: Session, run_id: int, actor, summary_override: str | None = None) -> Initiative | None:
    existing = db.scalar(select(Initiative).where(Initiative.run_id == run_id).order_by(Initiative.id).limit(1))
    if existing is not None:
        return existing
    rec = db.scalar(select(Recommendation).where(Recommendation.run_id == run_id).order_by(Recommendation.rank).limit(1))
    if rec is None:
        return None
    initiative = Initiative(
        run_id=run_id, recommendation_id=rec.id, title=rec.title,
        summary=summary_override or rec.recommendation_text,
        owner_role=rec.owner, priority=rec.priority, status="APPROVED",
        approved_by=actor.actor, approved_at=datetime.now(timezone.utc),
    )
    rec.status = "APPROVED"
    db.add(initiative)
    db.add(rec)
    db.commit()
    db.refresh(initiative)
    return initiative


# ---------------------------------------------------------------------------
# Contextual run builder
# ---------------------------------------------------------------------------
def _search_knowledge_documents(db: Session, *, query: str, limit: int = 10) -> list[dict[str, Any]]:
    from sqlalchemy import desc
    from db.models import KnowledgeDocument
    cleaned = (query or "").strip().lower()
    if not cleaned:
        return []
    tokens = [t for t in cleaned.split() if len(t) > 2]
    docs = db.scalars(select(KnowledgeDocument).order_by(desc(KnowledgeDocument.created_at)).limit(200)).all()
    hits = []
    for doc in docs:
        text = f"{doc.title} {doc.content}"
        score = sum(text.lower().count(t) for t in tokens)
        if score > 0:
            hits.append((score, doc))
    hits.sort(key=lambda x: x[0], reverse=True)
    return [{"document_id": d.id, "title": d.title, "domain": d.domain, "source_type": d.source_type, "preview": d.content[:240], "score": s} for s, d in hits[:limit]]


def _build_contextual_decision(payload: ContextualRunRequest, db: Session) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], bool]:
    from agents import cpo_agent, cto_agent
    from config.settings import MOCK_MODE, OPENAI_MODEL, PRODUCT_METRICS_PATH, SYSTEM_METRICS_PATH
    from orchestrator.decision_engine import STRATEGY_PROFILES, resolve
    from processor.metrics_processor import analyze_product_metrics, analyze_system_metrics, load_product_metrics, load_system_metrics
    from retrieval.memory import format_memory_for_prompt, retrieve_historical_context
    from sqlalchemy import select
    from db.models import ConnectorState, IngestedSignal

    active_mock_mode = MOCK_MODE if payload.mock_mode is None else payload.mock_mode
    strategy_profile = payload.strategy_profile if payload.strategy_profile in STRATEGY_PROFILES else "balanced"

    system_df = load_system_metrics(SYSTEM_METRICS_PATH)
    product_df = load_product_metrics(PRODUCT_METRICS_PATH)
    system_insights = analyze_system_metrics(system_df)
    product_insights = analyze_product_metrics(product_df)

    cpo_inputs_dict = payload.cpo_inputs.model_dump()
    cto_inputs_dict = payload.cto_inputs.model_dump()

    # Fetch ingested signals and connector reliability BEFORE agent calls
    ingested_signals = [
        {"id": s.id, "signal_type": s.signal_type, "severity": s.severity, "summary": s.summary, "connector_name": s.connector_name, "domain": s.domain}
        for s in db.scalars(select(IngestedSignal).order_by(IngestedSignal.created_at.desc()).limit(100)).all()
    ]
    connector_reliability = {
        c.name: c.reliability_score
        for c in db.scalars(select(ConnectorState)).all()
    }

    cto_result = cto_agent.run(system_insights, system_df.to_dict(), mock_mode=active_mock_mode, cto_inputs=cto_inputs_dict, ingested_signals=ingested_signals)
    cpo_result = cpo_agent.run(product_insights, product_df.to_dict(), mock_mode=active_mock_mode, cpo_inputs=cpo_inputs_dict, ingested_signals=ingested_signals)

    # Build structured analysis bundles for cross-agent reasoning
    cto_analysis = cto_agent.build_cto_analysis(system_insights, ingested_signals, cto_inputs_dict)
    cpo_analysis = cpo_agent.build_cpo_analysis(product_insights, ingested_signals, cpo_inputs_dict)

    # Knowledge retrieval
    fragments = [payload.knowledge_query or ""]
    for bundle in (cpo_inputs_dict, cto_inputs_dict):
        for vals in bundle.values():
            fragments.extend(vals[:2])
    query_text = " ".join(fragments).strip()
    knowledge_hits = _search_knowledge_documents(db, query=query_text, limit=payload.knowledge_limit)

    # Memory grounding
    memory = retrieve_historical_context(db, query=query_text, limit=6) if query_text else {}
    memory_text = format_memory_for_prompt(memory)

    context = {
        "cpo_inputs": cpo_inputs_dict,
        "cto_inputs": cto_inputs_dict,
        "knowledge_documents": knowledge_hits,
        "historical_memory": memory_text,
        "ingested_signals": ingested_signals,
        "connector_reliability": connector_reliability,
        "cto_analysis": cto_analysis,
        "cpo_analysis": cpo_analysis,
    }
    decision = resolve(cto_result, cpo_result, system_insights, product_insights, context=context, strategy_profile=strategy_profile, db=db)
    decision["metadata"] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "llm_provider": "mock" if active_mock_mode else "openai",
        "model": None if active_mock_mode else OPENAI_MODEL,
        "system_metrics_path": SYSTEM_METRICS_PATH,
        "product_metrics_path": PRODUCT_METRICS_PATH,
        "strategy_profile": strategy_profile,
        "context_sources": {
            "cpo_inputs": {k: len(v) for k, v in cpo_inputs_dict.items()},
            "cto_inputs": {k: len(v) for k, v in cto_inputs_dict.items()},
            "knowledge_documents": len(knowledge_hits),
            "memory_snippets": len(memory.get("prior_recommendations", [])) + len(memory.get("recent_signals", [])),
        },
    }
    return decision, system_insights, product_insights, active_mock_mode

