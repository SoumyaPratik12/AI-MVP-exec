"""services/cto_service.py — CTO domain service: infra, incidents, engineering, cost."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import and_, desc, func, select
from sqlalchemy.orm import Session

from db.models import IngestedSignal, Initiative, KpiMapping, Outcome, TaskItem
from services.domain_service import (
    _CTO_CONNECTORS, get_connector_health, get_initiatives,
    get_kpi_with_outcomes, get_signal_summary, get_signals,
    get_task_counts, get_tasks,
)

DOMAIN = "CTO"

# CTO-specific KPI names (used for seeding defaults)
DEFAULT_CTO_KPIS = [
    {"kpi_name": "deployment_frequency", "unit": "deploys/week", "owner_role": "CTO"},
    {"kpi_name": "mean_time_to_recovery", "unit": "minutes", "owner_role": "CTO"},
    {"kpi_name": "change_failure_rate", "unit": "%", "owner_role": "CTO"},
    {"kpi_name": "infrastructure_cost_per_user", "unit": "USD", "owner_role": "CTO"},
    {"kpi_name": "p95_api_latency", "unit": "ms", "owner_role": "CTO"},
    {"kpi_name": "error_rate", "unit": "%", "owner_role": "CTO"},
]


def get_dashboard(db: Session) -> dict[str, Any]:
    task_counts = get_task_counts(db, DOMAIN)
    signal_summary = get_signal_summary(db, _CTO_CONNECTORS, hours=24)
    kpis = get_kpi_with_outcomes(db, DOMAIN)
    initiatives = get_initiatives(db, DOMAIN)
    connectors = get_connector_health(db, _CTO_CONNECTORS)

    open_incidents = _count_incidents(db, hours=24)
    cost_anomalies = _count_cost_anomalies(db, hours=24)
    pipeline_failures = _count_pipeline_failures(db, hours=24)

    return {
        "domain": DOMAIN,
        "task_summary": task_counts,
        "open_tasks": task_counts.get("OPEN", 0) + task_counts.get("IN_PROGRESS", 0),
        "blocked_tasks": task_counts.get("BLOCKED", 0),
        "active_initiatives": sum(1 for i in initiatives if i.status in ("APPROVED", "IN_PROGRESS")),
        "kpi_count": len(kpis),
        "kpis_at_risk": sum(1 for k in kpis if k["status"] in ("at_risk", "breached")),
        "signal_summary": signal_summary,
        "open_incidents": open_incidents,
        "cost_anomalies": cost_anomalies,
        "pipeline_failures": pipeline_failures,
        "connector_health": connectors,
        "infra_risk_level": _infra_risk_level(signal_summary, open_incidents),
    }


def get_incidents(db: Session, hours: int = 48) -> list[dict[str, Any]]:
    signals = get_signals(db, {"cloudwatch", "datadog"}, hours=hours)
    return [
        {
            "id": s.id,
            "connector": s.connector_name,
            "signal_type": s.signal_type,
            "severity": s.severity,
            "entity_ref": s.entity_ref,
            "summary": s.summary,
            "created_at": s.created_at.isoformat(),
        }
        for s in signals
        if s.severity in ("critical", "high")
    ]


def get_infra_status(db: Session) -> dict[str, Any]:
    signal_summary = get_signal_summary(db, _CTO_CONNECTORS, hours=24)
    connectors = get_connector_health(db, _CTO_CONNECTORS)
    pipeline_failures = _count_pipeline_failures(db, hours=24)
    cost_anomalies = _count_cost_anomalies(db, hours=24)

    return {
        "risk_level": _infra_risk_level(signal_summary, signal_summary.get("critical", 0)),
        "signal_summary_24h": signal_summary,
        "pipeline_failures_24h": pipeline_failures,
        "cost_anomalies_24h": cost_anomalies,
        "connector_health": connectors,
        "recommendations": _infra_recommendations(signal_summary, pipeline_failures, cost_anomalies),
    }


def create_initiative(db: Session, *, title: str, summary: str, priority: str, run_id: int, actor: str) -> Initiative:
    record = Initiative(
        run_id=run_id, domain=DOMAIN, title=title, summary=summary,
        owner_role="CTO", priority=priority.upper(), status="PENDING_APPROVAL",
        approved_by=None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _count_incidents(db: Session, hours: int) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    return db.scalar(
        select(func.count(IngestedSignal.id)).where(
            and_(
                IngestedSignal.connector_name.in_({"cloudwatch", "datadog"}),
                IngestedSignal.severity.in_(["critical", "high"]),
                IngestedSignal.created_at >= cutoff,
            )
        )
    ) or 0


def _count_cost_anomalies(db: Session, hours: int) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    return db.scalar(
        select(func.count(IngestedSignal.id)).where(
            and_(
                IngestedSignal.signal_type.in_(["cost_anomaly", "cloud_alarm"]),
                IngestedSignal.created_at >= cutoff,
            )
        )
    ) or 0


def _count_pipeline_failures(db: Session, hours: int) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    return db.scalar(
        select(func.count(IngestedSignal.id)).where(
            and_(
                IngestedSignal.signal_type.in_(["pipeline_failure", "pipeline_instability"]),
                IngestedSignal.created_at >= cutoff,
            )
        )
    ) or 0


def _infra_risk_level(signal_summary: dict, open_incidents: int) -> str:
    critical = signal_summary.get("critical", 0)
    high = signal_summary.get("high", 0)
    if critical >= 3 or open_incidents >= 3:
        return "critical"
    if critical >= 1 or high >= 5:
        return "high"
    if high >= 1:
        return "medium"
    return "low"


def _infra_recommendations(signal_summary: dict, pipeline_failures: int, cost_anomalies: int) -> list[str]:
    recs = []
    if signal_summary.get("critical", 0):
        recs.append("Triage critical alarms immediately — check CloudWatch and Datadog dashboards.")
    if pipeline_failures:
        recs.append(f"{pipeline_failures} pipeline failure(s) detected — review CI/CD logs and rollback if needed.")
    if cost_anomalies:
        recs.append(f"{cost_anomalies} cost anomaly signal(s) — review cloud spend and rightsize resources.")
    if not recs:
        recs.append("Infrastructure appears healthy — continue monitoring.")
    return recs
