import json

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from db.models import AnalysisRun
from services.decision_runner import DecisionRunResult


def create_analysis_run(
    session: Session,
    run_result: DecisionRunResult,
    source_type: str,
    error_message: str | None = None,
) -> AnalysisRun:
    decision = run_result.decision
    record = AnalysisRun(
        source_type=source_type,
        status="completed" if error_message is None else "failed",
        mock_mode=run_result.mock_mode,
        llm_provider=decision["metadata"]["llm_provider"],
        model=decision["metadata"]["model"],
        priority=decision.get("priority"),
        system_metrics_path=run_result.system_metrics_path,
        product_metrics_path=run_result.product_metrics_path,
        artifact_path=run_result.artifact_path,
        error_message=error_message,
        decision_json=json.dumps(decision),
        system_insights_json=json.dumps(run_result.system_insights),
        product_insights_json=json.dumps(run_result.product_insights),
    )
    session.add(record)
    session.commit()
    session.refresh(record)
    return record


def list_analysis_runs(session: Session, limit: int = 20) -> list[AnalysisRun]:
    query = select(AnalysisRun).order_by(desc(AnalysisRun.created_at)).limit(limit)
    return list(session.scalars(query).all())


def get_analysis_run(session: Session, run_id: int) -> AnalysisRun | None:
    return session.get(AnalysisRun, run_id)


def count_recent_signals(session: Session, domain: str = None, source_type: str = None, hours: int = 24) -> int:
    \"\"\"Count ingested signals in recent hours, filter by domain/source_type.\"\"\"
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    query = select(func.count(IngestedSignal.id)).where(IngestedSignal.created_at >= cutoff)
    if domain:
        query = query.where(IngestedSignal.domain == domain)
    if source_type:
        query = query.where(IngestedSignal.source_type == source_type)
    return session.scalar(query)


def list_recent_rule_executions(session: Session, limit: int = 50) -> list[AuditLog]:
    \"\"\"List recent RULE_EVALUATED audit logs.\"\"\"
    query = select(AuditLog).where(AuditLog.action == "RULE_EVALUATED").order_by(desc(AuditLog.created_at)).limit(limit)
    return session.scalars(query).all()
