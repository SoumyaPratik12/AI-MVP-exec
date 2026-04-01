"""api/routes/webhooks.py — Inbound webhook ingestion from external systems."""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from db.database import SessionLocal
from db.models import AuditLog, ConnectorState, IngestedSignal
from sqlalchemy import select

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

# Supported source types that can post webhooks
_WEBHOOK_SOURCES = {"datadog", "pagerduty", "github", "jira", "zendesk", "generic"}


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class WebhookPayload(BaseModel):
    source: str
    event_type: str
    title: str
    summary: str
    severity: str = "info"
    entity_ref: str | None = None
    domain: str = "technical"
    signal_timestamp: datetime | None = None
    metadata: dict[str, Any] = {}


class WebhookResponse(BaseModel):
    signal_id: int
    connector_name: str
    signal_type: str
    rules_evaluated: int


def _verify_signature(body: bytes, secret: str, signature: str | None) -> bool:
    """HMAC-SHA256 signature verification (optional — only enforced if secret configured)."""
    if not secret or not signature:
        return True
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/{source}", response_model=WebhookResponse)
async def ingest_webhook(
    source: str,
    request: Request,
    db: Session = Depends(get_db),
    x_hub_signature: str | None = Header(default=None, alias="X-Hub-Signature-256"),
    x_webhook_secret: str | None = Header(default=None, alias="X-Webhook-Secret"),
) -> WebhookResponse:
    if source not in _WEBHOOK_SOURCES:
        raise HTTPException(422, f"Unknown webhook source '{source}'. Supported: {sorted(_WEBHOOK_SOURCES)}")

    body = await request.body()

    # Signature check if secret provided
    from config.settings import APP_API_KEY
    secret = x_webhook_secret or APP_API_KEY or ""
    if not _verify_signature(body, secret, x_hub_signature):
        raise HTTPException(401, "Webhook signature verification failed")

    try:
        raw = json.loads(body)
    except Exception:
        raise HTTPException(400, "Invalid JSON body")

    # Normalize the raw payload into a standard signal
    signal_data = _normalize_webhook(source, raw)

    # Persist signal
    signal = IngestedSignal(
        connector_name=source,
        signal_type=signal_data["signal_type"],
        domain=signal_data["domain"],
        source_type=source,
        entity_ref=signal_data.get("entity_ref"),
        severity=signal_data["severity"],
        signal_timestamp=signal_data.get("signal_timestamp") or datetime.now(timezone.utc),
        summary=signal_data["summary"],
        raw_metadata_json=json.dumps(raw),
    )
    db.add(signal)

    # Update connector state last_synced_at
    state = db.scalar(select(ConnectorState).where(ConnectorState.name == source))
    if state:
        state.last_synced_at = datetime.now(timezone.utc)
        state.status = "healthy"
        db.add(state)

    db.add(AuditLog(
        actor="webhook", actor_role="SYSTEM",
        action="WEBHOOK_INGESTED", entity_type="ingested_signal", entity_id=None,
        details_json=json.dumps({"source": source, "signal_type": signal_data["signal_type"],
                                  "severity": signal_data["severity"]}),
    ))
    db.commit()
    db.refresh(signal)

    # Trigger workflow rule evaluation for event-based rules
    rules_evaluated = _trigger_event_rules(db, source, signal_data["signal_type"])

    return WebhookResponse(
        signal_id=signal.id,
        connector_name=source,
        signal_type=signal_data["signal_type"],
        rules_evaluated=rules_evaluated,
    )


def _normalize_webhook(source: str, raw: dict[str, Any]) -> dict[str, Any]:
    """Map source-specific payloads to a common signal shape."""
    if source == "datadog":
        return {
            "signal_type": "monitor_alert",
            "domain": "technical",
            "severity": _dd_severity(raw.get("alert_type", "info")),
            "entity_ref": raw.get("monitor_name") or raw.get("id"),
            "summary": raw.get("title") or raw.get("body", "Datadog alert"),
            "signal_timestamp": _parse_ts(raw.get("date_happened")),
        }
    if source == "pagerduty":
        return {
            "signal_type": "incident",
            "domain": "technical",
            "severity": "critical" if raw.get("urgency") == "high" else "high",
            "entity_ref": raw.get("incident", {}).get("id"),
            "summary": raw.get("incident", {}).get("title", "PagerDuty incident"),
            "signal_timestamp": _parse_ts(raw.get("incident", {}).get("created_at")),
        }
    if source == "github":
        action = raw.get("action", "")
        return {
            "signal_type": "pipeline_failure" if action in ("failed", "completed") else "pr_event",
            "domain": "technical",
            "severity": "high" if action == "failed" else "info",
            "entity_ref": raw.get("repository", {}).get("full_name"),
            "summary": f"[github/{action}] {raw.get('repository', {}).get('full_name', '')}",
            "signal_timestamp": None,
        }
    if source == "jira":
        issue = raw.get("issue", {})
        fields = issue.get("fields", {})
        return {
            "signal_type": "engineering_issue",
            "domain": "technical",
            "severity": "high" if (fields.get("priority") or {}).get("name") in ("Blocker", "Critical") else "medium",
            "entity_ref": issue.get("key"),
            "summary": f"[jira] {fields.get('summary', 'Jira event')}",
            "signal_timestamp": _parse_ts(fields.get("updated")),
        }
    if source == "zendesk":
        ticket = raw.get("ticket", raw)
        return {
            "signal_type": "support_ticket",
            "domain": "product",
            "severity": "high" if ticket.get("priority") in ("urgent", "high") else "medium",
            "entity_ref": str(ticket.get("id", "")),
            "summary": f"[zendesk] {ticket.get('subject', 'Support ticket')}",
            "signal_timestamp": _parse_ts(ticket.get("created_at")),
        }
    # generic fallback
    return {
        "signal_type": raw.get("event_type", "generic_event"),
        "domain": raw.get("domain", "technical"),
        "severity": raw.get("severity", "info"),
        "entity_ref": raw.get("entity_ref"),
        "summary": raw.get("summary") or raw.get("title", f"Webhook from {source}"),
        "signal_timestamp": _parse_ts(raw.get("timestamp")),
    }


def _dd_severity(alert_type: str) -> str:
    return {"error": "critical", "warning": "high", "info": "info", "success": "info"}.get(alert_type, "medium")


def _parse_ts(value: Any) -> datetime | None:
    if value is None:
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, tz=timezone.utc)
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except Exception:
        return None


def _trigger_event_rules(db: Session, source: str, signal_type: str) -> int:
    """Evaluate event-triggered workflow rules after a webhook arrives."""
    try:
        from services.workflow_engine import evaluate_rules
        from db.models import WorkflowRule
        event_triggers = {"kpi_breach", "incident", "ticket_spike"}
        rules = db.scalars(
            select(WorkflowRule).where(
                WorkflowRule.enabled == True,  # noqa: E712
                WorkflowRule.trigger_type.in_(event_triggers),
            )
        ).all()
        if not rules:
            return 0
        from services.workflow_engine import _evaluate_single_rule, _audit_rule_execution, _utc_now
        count = 0
        for rule in rules:
            try:
                matched, results = _evaluate_single_rule(db, rule)
                rule.last_evaluated_at = _utc_now()
                db.add(rule)
                _audit_rule_execution(db, rule.id, matched, results)
                count += 1
            except Exception as exc:
                logger.warning("Rule %s failed during webhook eval: %s", rule.name, exc)
        db.commit()
        return count
    except Exception as exc:
        logger.error("Webhook rule trigger failed: %s", exc)
        return 0
