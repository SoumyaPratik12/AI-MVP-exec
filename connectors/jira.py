"""connectors/jira.py — Jira engineering connector."""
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

_SEVERITY_MAP = {"Blocker": "critical", "Critical": "critical", "Major": "high", "Minor": "medium", "Trivial": "low"}
_TECH_DEBT_LABELS = {"tech-debt", "technical-debt", "refactor", "cleanup", "toil"}
_BUG_TYPES = {"Bug", "Defect"}


@register
class JiraConnector(BaseConnector):
    name = "jira"
    source_type = "engineering"

    def _base_url(self) -> str:
        return (self.config.get("base_url") or os.getenv("JIRA_BASE_URL", "")).rstrip("/")

    def _auth_header(self) -> str:
        email = self.config.get("email") or os.getenv("JIRA_EMAIL", "")
        token = self.config.get("api_token") or os.getenv("JIRA_API_TOKEN", "")
        creds = base64.b64encode(f"{email}:{token}".encode()).decode()
        return f"Basic {creds}"

    def healthcheck(self) -> bool:
        return bool(self._base_url() and os.getenv("JIRA_API_TOKEN", self.config.get("api_token", "")))

    def fetch(self) -> list[dict[str, Any]]:
        base_url = self._base_url()
        if not base_url or not self.healthcheck():
            logger.warning("Jira connector: missing credentials — returning empty payload.")
            return []
        jql = "updated >= -1d AND (status = Blocked OR priority in (Blocker, Critical) OR labels in (tech-debt, technical-debt)) ORDER BY updated DESC"
        url = f"{base_url}/rest/api/3/search?jql={urllib.request.quote(jql)}&maxResults=50&fields=summary,status,priority,issuetype,labels,updated"
        req = urllib.request.Request(url, headers={"Authorization": self._auth_header(), "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode()).get("issues", [])
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"Jira API error {exc.code}: {exc.reason}") from exc

    def normalize(self, raw: list[dict[str, Any]]) -> list[NormalizedSignal]:
        signals: list[NormalizedSignal] = []
        for issue in raw:
            fields = issue.get("fields", {})
            priority_name = (fields.get("priority") or {}).get("name", "Minor")
            issue_type = (fields.get("issuetype") or {}).get("name", "Task")
            labels = {lbl.lower() for lbl in (fields.get("labels") or [])}
            status_name = (fields.get("status") or {}).get("name", "")
            updated = fields.get("updated")
            ts = datetime.fromisoformat(updated.replace("Z", "+00:00")) if updated else datetime.now(timezone.utc)

            if issue_type in _BUG_TYPES:
                signal_type, domain = "bug_cluster", "technical"
            elif labels & _TECH_DEBT_LABELS:
                signal_type, domain = "tech_debt", "technical"
            elif status_name == "Blocked":
                signal_type, domain = "delivery_blocker", "technical"
            else:
                signal_type, domain = "engineering_issue", "technical"

            signals.append(NormalizedSignal(
                signal_type=signal_type,
                domain=domain,
                source_type=self.source_type,
                entity_ref=issue.get("key"),
                severity=_SEVERITY_MAP.get(priority_name, "medium"),
                signal_timestamp=ts,
                summary=f"[{issue_type}/{priority_name}] {fields.get('summary', '')}",
                raw_metadata={"key": issue.get("key"), "status": status_name, "labels": list(labels)},
            ))
        return signals
