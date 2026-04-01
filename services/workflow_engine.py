"""services/workflow_engine.py — Full workflow execution engine: event + schedule triggers, action dispatch."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from db.models import (
    AuditLog, IngestedSignal, Initiative, KpiMapping,
    Outcome, TaskItem, WorkflowRule, _utc_now,
)
from services.alerts import send_rule_alert

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def evaluate_rules(db: Session) -> list[dict[str, Any]]:
    """Evaluate all enabled rules; skip schedule rules not yet due."""
    rules = db.scalars(select(WorkflowRule).where(WorkflowRule.enabled == True)).all()  # noqa: E712
    executions = []
    for rule in rules:
        try:
            if rule.trigger_type == "schedule" and not _schedule_due(rule):
                continue
            matched, results = _evaluate_single_rule(db, rule)
            rule.last_evaluated_at = _utc_now()
            db.add(rule)
            _audit_rule_execution(db, rule.id, matched, results)
            executions.append({"rule_id": rule.id, "rule_name": rule.name,
                                "trigger_type": rule.trigger_type,
                                "domain": getattr(rule, "domain", "SHARED"),
                                "matched": matched,
                                "action_results": results, "executed_at": _utc_now()})
        except Exception as exc:
            logger.error("Rule %s failed: %s", rule.name, exc)
            executions.append({"rule_id": rule.id, "rule_name": rule.name, "error": str(exc)})
    db.commit()
    return executions


def evaluate_rules_for_domain(db: Session, domain: str) -> list[dict[str, Any]]:
    """Evaluate only rules matching the given domain (or SHARED)."""
    rules = db.scalars(
        select(WorkflowRule)
        .where(WorkflowRule.enabled == True)  # noqa: E712
        .where(WorkflowRule.domain.in_([domain, "SHARED"]))
    ).all()
    executions = []
    for rule in rules:
        try:
            if rule.trigger_type == "schedule" and not _schedule_due(rule):
                continue
            matched, results = _evaluate_single_rule(db, rule)
            rule.last_evaluated_at = _utc_now()
            db.add(rule)
            _audit_rule_execution(db, rule.id, matched, results)
            executions.append({"rule_id": rule.id, "rule_name": rule.name,
                                "domain": getattr(rule, "domain", "SHARED"),
                                "matched": matched, "action_results": results})
        except Exception as exc:
            logger.error("Rule %s (domain=%s) failed: %s", rule.name, domain, exc)
            executions.append({"rule_id": rule.id, "rule_name": rule.name, "error": str(exc)})
    db.commit()
    return executions


def evaluate_single_rule(db: Session, rule: WorkflowRule) -> list[dict]:
    matched, results = _evaluate_single_rule(db, rule)
    rule.last_evaluated_at = _utc_now()
    db.add(rule)
    _audit_rule_execution(db, rule.id, matched, results)
    db.commit()
    return [{"matched": matched, "results": results}]


def evaluate_single_rule_forced(db: Session, rule: WorkflowRule) -> list[dict]:
    """Force-execute actions regardless of condition — used for manual evaluation."""
    results = _dispatch_actions(db, rule, context={"forced": True})
    rule.last_evaluated_at = _utc_now()
    db.add(rule)
    _audit_rule_execution(db, rule.id, True, results)
    db.commit()
    return [{"matched": True, "forced": True, "results": results}]


def list_executions(db: Session) -> list[dict]:
    rows = db.scalars(
        select(AuditLog)
        .where(AuditLog.action == "RULE_EVALUATED")
        .order_by(AuditLog.created_at.desc())
        .limit(100)
    ).all()
    return [{"id": r.id, "rule_id": r.entity_id, "created_at": r.created_at.isoformat(),
             "details": json.loads(r.details_json)} for r in rows]


# ---------------------------------------------------------------------------
# Condition evaluators
# ---------------------------------------------------------------------------

def _schedule_due(rule: WorkflowRule) -> bool:
    if rule.last_evaluated_at is None:
        return True
    due_at = rule.last_evaluated_at + timedelta(minutes=rule.schedule_interval_minutes)
    return _utc_now() >= due_at


def _evaluate_single_rule(db: Session, rule: WorkflowRule) -> tuple[bool, list[str]]:
    condition = json.loads(rule.condition_json)
    trigger = rule.trigger_type.lower()

    matched = False
    if trigger == "kpi_breach":
        matched = _check_kpi_breach(db, condition)
    elif trigger == "incident":
        matched = _check_incident(db, condition)
    elif trigger == "ticket_spike":
        matched = _check_ticket_spike(db, condition)
    elif trigger == "schedule":
        matched = True  # schedule rules always fire when due
    elif trigger == "kpi_miss":
        matched = _check_kpi_miss(db, condition)
    elif trigger == "support_volume_threshold":
        matched = _check_support_volume(db, condition)
    elif trigger == "aws_spend_spike":
        matched = _check_aws_spend(db, condition)
    else:
        logger.warning("Unknown trigger_type: %s", trigger)
        return False, []

    if not matched:
        return False, []

    results = _dispatch_actions(db, rule, context={"trigger": trigger, "condition": condition})
    return True, results


def _check_kpi_breach(db: Session, condition: dict) -> bool:
    """Signal count for a domain exceeds threshold in window."""
    domain = condition.get("domain", "product")
    threshold = condition.get("threshold", 5)
    window_hours = condition.get("window_hours", 24)
    cutoff = _utc_now() - timedelta(hours=window_hours)
    count = db.scalar(
        select(func.count()).where(
            and_(IngestedSignal.domain == domain, IngestedSignal.created_at >= cutoff,
                 IngestedSignal.severity.in_(["critical", "high"]))
        )
    ) or 0
    return count >= threshold


def _check_incident(db: Session, condition: dict) -> bool:
    """Critical/high signals from observability connectors."""
    window_hours = condition.get("window_hours", 1)
    threshold = condition.get("threshold", 1)
    cutoff = _utc_now() - timedelta(hours=window_hours)
    count = db.scalar(
        select(func.count()).where(
            and_(IngestedSignal.created_at >= cutoff,
                 IngestedSignal.severity == "critical",
                 IngestedSignal.source_type.in_(["observability", "cloud_metrics", "delivery"]))
        )
    ) or 0
    return count >= threshold


def _check_ticket_spike(db: Session, condition: dict) -> bool:
    threshold = condition.get("threshold", 20)
    window_hours = condition.get("window_hours", 24)
    cutoff = _utc_now() - timedelta(hours=window_hours)
    count = db.scalar(
        select(func.count()).where(
            and_(IngestedSignal.domain == "product",
                 IngestedSignal.source_type == "support",
                 IngestedSignal.created_at >= cutoff)
        )
    ) or 0
    return count >= threshold


def _check_kpi_miss(db: Session, condition: dict) -> bool:
    kpi_name = condition.get("kpi_name", "error_rate")
    ratio = condition.get("ratio", 0.9)
    cutoff = _utc_now() - timedelta(hours=24)
    outcomes = db.scalars(
        select(Outcome).where(Outcome.metric_name == kpi_name, Outcome.recorded_at >= cutoff)
    ).all()
    return any(
        o.current_value is not None and o.target_value is not None
        and o.current_value < o.target_value * ratio
        for o in outcomes
    )


def _check_support_volume(db: Session, condition: dict) -> bool:
    threshold = condition.get("threshold", 50)
    window_hours = condition.get("window_hours", 24)
    cutoff = _utc_now() - timedelta(hours=window_hours)
    count = db.scalar(
        select(func.count()).where(
            and_(IngestedSignal.domain == "support", IngestedSignal.created_at >= cutoff)
        )
    ) or 0
    return count > threshold


def _check_aws_spend(db: Session, condition: dict) -> bool:
    cutoff = _utc_now() - timedelta(hours=24)
    count = db.scalar(
        select(func.count()).where(
            and_(IngestedSignal.connector_name == "cloudwatch",
                 IngestedSignal.created_at >= cutoff,
                 IngestedSignal.severity == "warning")
        )
    ) or 0
    return count > 5


# ---------------------------------------------------------------------------
# Action dispatcher
# ---------------------------------------------------------------------------

def _dispatch_actions(db: Session, rule: WorkflowRule, context: dict) -> list[str]:
    actions = json.loads(rule.action_json)
    if isinstance(actions, dict):
        actions = [actions]
    results = []
    for action in actions:
        action_type = action.get("type", "")
        try:
            if action_type == "create_task":
                result = _action_create_task(db, rule, action, context)
            elif action_type == "escalate_initiative":
                result = _action_escalate_initiative(db, action, context)
            elif action_type == "notify_slack":
                send_rule_alert(rule.name, rule.trigger_type, action.get("message", ""))
                result = "Sent Slack alert"
            elif action_type == "trigger_run":
                result = _action_trigger_run(db, rule, action)
            elif action_type == "update_kpi_status":
                result = _action_update_kpi_status(db, action)
            else:
                result = f"Unknown action type: {action_type}"
            results.append(result)
        except Exception as exc:
            logger.error("Action %s failed in rule %s: %s", action_type, rule.name, exc)
            results.append(f"Action {action_type} failed: {exc}")
    return results


def _action_create_task(db: Session, rule: WorkflowRule, action: dict, context: dict) -> str:
    title = action.get("title") or f"Auto-task: {rule.name} ({rule.trigger_type})"
    rule_domain = getattr(rule, "domain", "SHARED")
    task = TaskItem(
        title=title,
        description=action.get("description", f"Created by workflow rule '{rule.name}'. Context: {json.dumps(context)}"),
        priority=action.get("priority", "HIGH"),
        assigned_owner=action.get("assigned_owner"),
        initiative_id=action.get("initiative_id"),
        domain=action.get("domain", rule_domain),
    )
    db.add(task)
    db.flush()
    return f"Created task #{task.id}: {title}"


def _action_escalate_initiative(db: Session, action: dict, context: dict) -> str:
    initiative_id = action.get("initiative_id")
    level = action.get("level", "MANAGER")
    if initiative_id:
        initiative = db.get(Initiative, initiative_id)
    else:
        # Escalate most recent active initiative
        initiative = db.scalar(
            select(Initiative)
            .where(Initiative.status.in_(["PENDING_APPROVAL", "APPROVED", "IN_PROGRESS"]))
            .order_by(Initiative.created_at.desc())
        )
    if initiative is None:
        return "No initiative found to escalate"
    initiative.status = "ESCALATED"
    db.add(initiative)
    return f"Escalated initiative #{initiative.id} to level {level}"


def _action_trigger_run(db: Session, rule: WorkflowRule, action: dict) -> str:
    try:
        from services.decision_runner import execute_decision_run
        from config.settings import SYSTEM_METRICS_PATH, PRODUCT_METRICS_PATH, MOCK_MODE
        result = execute_decision_run(
            system_metrics_path=SYSTEM_METRICS_PATH,
            product_metrics_path=PRODUCT_METRICS_PATH,
            mock_mode=action.get("mock_mode", MOCK_MODE),
            save_artifact=False,
            strategy_profile=action.get("strategy_profile", "balanced"),
        )
        return f"Triggered analysis run (mock={result.mock_mode})"
    except Exception as exc:
        return f"trigger_run failed: {exc}"


def _action_update_kpi_status(db: Session, action: dict) -> str:
    kpi_name = action.get("kpi_name")
    if not kpi_name:
        return "update_kpi_status: kpi_name required"
    mapping = db.scalar(select(KpiMapping).where(KpiMapping.kpi_name == kpi_name))
    if mapping is None:
        return f"KPI '{kpi_name}' not found"
    # Record a new outcome snapshot
    outcome = Outcome(
        initiative_id=mapping.initiative_id or 0,
        metric_name=kpi_name,
        current_value=action.get("current_value"),
        target_value=mapping.target_value,
        unit=mapping.unit,
        status=action.get("status", "tracking"),
        notes=action.get("notes", f"Auto-updated by workflow rule"),
    )
    if mapping.initiative_id:
        db.add(outcome)
    return f"Updated KPI status for '{kpi_name}'"


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

def _audit_rule_execution(db: Session, rule_id: int, matched: bool, results: list[str]) -> None:
    db.add(AuditLog(
        actor="workflow_engine", actor_role="SYSTEM",
        action="RULE_EVALUATED", entity_type="workflow_rule", entity_id=rule_id,
        details_json=json.dumps({"matched": matched, "results": results}),
    ))
