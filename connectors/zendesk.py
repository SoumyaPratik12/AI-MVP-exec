"""connectors/zendesk.py — Zendesk support connector."""
from __future__ import annotations

import base64
import json
import logging
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

from connectors.base import BaseConnector, NormalizedSignal
from connectors.registry import register

logger = logging.getLogger(__name__)

_CHURN_KEYWORDS = {"cancel", "cancellation", "refund", "leaving", "switching", "competitor", "unsubscribe"}
_FRICTION_KEYWORDS = {"confusing", "broken", "doesn't work", "error", "bug", "slow", "crash", "stuck", "can't"}
_PRIORITY_MAP = {"urgent": "critical", "high": "high", "normal": "medium", "low": "low"}


@register
class ZendeskConnector(BaseConnector):
    name = "zendesk"
    source_type = "support"

    def _base_url(self) -> str:
        subdomain = self.config.get("subdomain") or os.getenv("ZENDESK_SUBDOMAIN", "")
        return f"https://{subdomain}.zendesk.com" if subdomain else ""

    def _auth_header(self) -> str:
        email = self.config.get("email") or os.getenv("ZENDESK_EMAIL", "")
        token = self.config.get("api_token") or os.getenv("ZENDESK_API_TOKEN", "")
        creds = base64.b64encode(f"{email}/token:{token}".encode()).decode()
        return f"Basic {creds}"

    def healthcheck(self) -> bool:
        return bool(self._base_url() and os.getenv("ZENDESK_API_TOKEN", self.config.get("api_token", "")))

    def fetch(self) -> list[dict[str, Any]]:
        base_url = self._base_url()
        if not base_url or not self.healthcheck():
            logger.warning("Zendesk connector: missing credentials — returning empty payload.")
            return []
        url = f"{base_url}/api/v2/tickets.json?sort_by=created_at&sort_order=desc&per_page=50"
        req = urllib.request.Request(url, headers={"Authorization": self._auth_header(), "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode()).get("tickets", [])
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"Zendesk API error {exc.code}: {exc.reason}") from exc

    def normalize(self, raw: list[dict[str, Any]]) -> list[NormalizedSignal]:
        signals: list[NormalizedSignal] = []
        for ticket in raw:
            subject = (ticket.get("subject") or "").lower()
            description = (ticket.get("description") or "").lower()
            text = f"{subject} {description}"
            priority = ticket.get("priority") or "normal"
            created_at = ticket.get("created_at")
            ts = datetime.fromisoformat(created_at.replace("Z", "+00:00")) if created_at else datetime.now(timezone.utc)

            is_churn = any(kw in text for kw in _CHURN_KEYWORDS)
            is_friction = any(kw in text for kw in _FRICTION_KEYWORDS)

            if is_churn:
                signal_type, severity = "churn_risk", "high"
            elif is_friction:
                signal_type, severity = "user_friction", _PRIORITY_MAP.get(priority, "medium")
            else:
                signal_type, severity = "support_ticket", _PRIORITY_MAP.get(priority, "low")

            signals.append(NormalizedSignal(
                signal_type=signal_type,
                domain="product",
                source_type=self.source_type,
                entity_ref=str(ticket.get("id")),
                severity=severity,
                signal_timestamp=ts,
                summary=f"[{signal_type}] {ticket.get('subject', '')[:200]}",
                raw_metadata={"ticket_id": ticket.get("id"), "status": ticket.get("status"), "priority": priority, "tags": ticket.get("tags", [])},
            ))
        return signals
