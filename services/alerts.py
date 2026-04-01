"""services/alerts.py — Slack/webhook alert digests for high-priority recommendations and workflow rules."""
from __future__ import annotations

import json
import logging
import urllib.request
import urllib.error
from datetime import datetime, timezone
from typing import Any

from config.settings import ALERT_MIN_PRIORITY, ALERT_WEBHOOK_URL, SLACK_WEBHOOK_URL

logger = logging.getLogger(__name__)

_PRIORITY_ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}


def should_alert(priority: str) -> bool:
    threshold = _PRIORITY_ORDER.get(ALERT_MIN_PRIORITY, 1)
    return _PRIORITY_ORDER.get(priority, 99) <= threshold


def send_run_digest(run_id: int, recommendations: list[dict[str, Any]], strategy_profile: str) -> None:
    """Send a digest of high-priority recommendations after a run completes."""
    high_priority = [r for r in recommendations if should_alert(r.get("priority", "P3"))]
    if not high_priority:
        logger.debug("No high-priority recommendations to alert for run %d.", run_id)
        return

    message = _build_digest_message(run_id, high_priority, strategy_profile)
    _dispatch(message)


def send_connector_error(connector_name: str, error: str) -> None:
    message = {
        "text": f":warning: *Connector error*: `{connector_name}`\\n```{error[:500]}```",
        "run_id": None,
        "event": "connector_error",
        "connector": connector_name,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    _dispatch(message)


def send_rule_alert(rule_name: str, trigger_fired: str, action_taken: str = "") -> None:
    """Send alert for workflow rule execution."""
    message = {
        "text": f":robot_face: *Workflow Rule Fired*: `{rule_name}` (trigger: {trigger_fired})\\nAction: {action_taken}",
        "event": "workflow_rule_fired",
        "rule": rule_name,
        "trigger": trigger_fired,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    _dispatch(message)


def _build_digest_message(run_id: int, recommendations: list[dict[str, Any]], profile: str) -> dict[str, Any]:
    lines = [f"*Run #{run_id}* | Profile: `{profile}` | {len(recommendations)} high-priority action(s)"]
    for r in recommendations[:5]:
        lines.append(f"  • [{r.get('priority')}] {r.get('title')} — owner: {r.get('owner')} | score: {r.get('total_score', 0):.2f}")
    return {
        "text": "\n".join(lines),
        "run_id": run_id,
        "event": "run_digest",
        "recommendation_count": len(recommendations),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def _dispatch(payload: dict[str, Any]) -> None:
    _send_slack(payload)
    _send_webhook(payload)


def _send_slack(payload: dict[str, Any]) -> None:
    if not SLACK_WEBHOOK_URL:
        return
    body = json.dumps({"text": payload.get("text", "")}).encode()
    req = urllib.request.Request(SLACK_WEBHOOK_URL, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5):
            logger.info("Slack alert sent for event: %s", payload.get("event"))
    except Exception as exc:
        logger.warning("Slack alert failed: %s", exc)


def _send_webhook(payload: dict[str, Any]) -> None:
    if not ALERT_WEBHOOK_URL:
        return
    body = json.dumps(payload).encode()
    req = urllib.request.Request(ALERT_WEBHOOK_URL, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5):
            logger.info("Webhook alert sent for event: %s", payload.get("event"))
    except Exception as exc:
        logger.warning("Webhook alert failed: %s", exc)
