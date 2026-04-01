"""services/domain_service.py — Domain-aware query helpers shared by CTO and CPO services."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import and_, desc, func, select
from sqlalchemy.orm import Session

from db.models import (
    ConnectorState, IngestedSignal, Initiative, KpiMapping,
    Outcome, TaskItem, WorkflowRule,
)

# Connector → domain mapping
_CTO_CONNECTORS = {"cloudwatch", "datadog", "cicd", "jira"}
_CPO_CONNECTORS = {"posthog", "hubspot", "zendesk"}

_VALID_DOMAINS = {"CTO", "CPO", "SHARED"}


def _domain_filter(model, domain: str):
    """Return a SQLAlchemy filter that includes the requested domain + SHARED."""
    return model.domain.in_([domain, "SHARED"])


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

def get_tasks(db: Session, domain: str, status: str | None = None) -> list[TaskItem]:
    q = select(TaskItem).where(_domain_filter(TaskItem, domain)).order_by(desc(TaskItem.created_at))
    if status:
        q = q.where(TaskItem.status == status.upper())
    return list(db.scalars(q).all())


def get_task_counts(db: Session, domain: str) -> dict[str, int]:
    rows = db.execute(
        select(TaskItem.status, func.count(TaskItem.id))
        .where(_domain_filter(TaskItem, domain))
        .group_by(TaskItem.status)
    ).all()
    return {status: count for status, count in rows}


# ---------------------------------------------------------------------------
# KPIs
# ---------------------------------------------------------------------------

def get_kpis(db: Session, domain: str) -> list[KpiMapping]:
    """KPIs are domain-exact (no SHARED fallback — KPIs belong to one domain)."""
    return list(db.scalars(
        select(KpiMapping).where(KpiMapping.domain == domain).order_by(desc(KpiMapping.created_at))
    ).all())


def get_kpi_with_outcomes(db: Session, domain: str) -> list[dict[str, Any]]:
    kpis = get_kpis(db, domain)
    result = []
    for kpi in kpis:
        latest_outcome = db.scalar(
            select(Outcome)
            .where(Outcome.initiative_id == kpi.initiative_id)
            .where(Outcome.metric_name == kpi.kpi_name)
            .order_by(desc(Outcome.recorded_at))
        ) if kpi.initiative_id else None
        result.append({
            "id": kpi.id,
            "kpi_name": kpi.kpi_name,
            "domain": kpi.domain,
            "owner_role": kpi.owner_role,
            "target_value": kpi.target_value,
            "unit": kpi.unit,
            "initiative_id": kpi.initiative_id,
            "current_value": latest_outcome.current_value if latest_outcome else None,
            "status": latest_outcome.status if latest_outcome else "no_data",
        })
    return result


# ---------------------------------------------------------------------------
# Initiatives
# ---------------------------------------------------------------------------

def get_initiatives(db: Session, domain: str, status: str | None = None) -> list[Initiative]:
    q = select(Initiative).where(_domain_filter(Initiative, domain)).order_by(desc(Initiative.created_at))
    if status:
        q = q.where(Initiative.status == status.upper())
    return list(db.scalars(q).all())


# ---------------------------------------------------------------------------
# Outcomes
# ---------------------------------------------------------------------------

def get_outcomes(db: Session, domain: str) -> list[Outcome]:
    return list(db.scalars(
        select(Outcome).where(_domain_filter(Outcome, domain)).order_by(desc(Outcome.recorded_at))
    ).all())


# ---------------------------------------------------------------------------
# Signals
# ---------------------------------------------------------------------------

def get_signals(db: Session, domain_connectors: set[str], hours: int = 48, severity: str | None = None) -> list[IngestedSignal]:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    q = select(IngestedSignal).where(
        and_(
            IngestedSignal.connector_name.in_(domain_connectors),
            IngestedSignal.created_at >= cutoff,
        )
    ).order_by(desc(IngestedSignal.created_at)).limit(100)
    if severity:
        q = q.where(IngestedSignal.severity == severity)
    return list(db.scalars(q).all())


def get_signal_summary(db: Session, domain_connectors: set[str], hours: int = 24) -> dict[str, Any]:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    rows = db.execute(
        select(IngestedSignal.severity, func.count(IngestedSignal.id))
        .where(
            and_(
                IngestedSignal.connector_name.in_(domain_connectors),
                IngestedSignal.created_at >= cutoff,
            )
        )
        .group_by(IngestedSignal.severity)
    ).all()
    counts = {sev: cnt for sev, cnt in rows}
    return {
        "total": sum(counts.values()),
        "critical": counts.get("critical", 0),
        "high": counts.get("high", 0),
        "medium": counts.get("medium", 0),
        "info": counts.get("info", 0),
    }


# ---------------------------------------------------------------------------
# Workflow rules
# ---------------------------------------------------------------------------

def get_workflow_rules(db: Session, domain: str) -> list[WorkflowRule]:
    return list(db.scalars(
        select(WorkflowRule)
        .where(_domain_filter(WorkflowRule, domain))
        .where(WorkflowRule.enabled == True)  # noqa: E712
        .order_by(desc(WorkflowRule.created_at))
    ).all())


# ---------------------------------------------------------------------------
# Connector health
# ---------------------------------------------------------------------------

def get_connector_health(db: Session, connector_names: set[str]) -> list[dict[str, Any]]:
    states = db.scalars(
        select(ConnectorState).where(ConnectorState.name.in_(connector_names))
    ).all()
    return [
        {
            "name": s.name,
            "display_name": s.display_name,
            "status": s.status,
            "last_synced_at": s.last_synced_at.isoformat() if s.last_synced_at else None,
            "last_error": s.last_error,
            "reliability_score": s.reliability_score,
        }
        for s in states
    ]
