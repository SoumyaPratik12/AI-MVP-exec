"""connectors/datadog.py — Datadog observability connector."""
from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any

import urllib.request
import urllib.error
import json

from connectors.base import BaseConnector, NormalizedSignal
from connectors.registry import register

logger = logging.getLogger(__name__)

_SEVERITY_MAP = {
    "Alert": "critical",
    "Warning": "high",
    "No Data": "medium",
    "OK": "info",
}


@register
class DatadogConnector(BaseConnector):
    name = "datadog"
    source_type = "observability"

    def _api_key(self) -> str:
        return self.config.get("api_key") or os.getenv("DATADOG_API_KEY", "")

    def _app_key(self) -> str:
        return self.config.get("app_key") or os.getenv("DATADOG_APP_KEY", "")

    def _site(self) -> str:
        return self.config.get("site") or os.getenv("DATADOG_SITE", "datadoghq.com")

    def healthcheck(self) -> bool:
        return bool(self._api_key() and self._app_key())

    def fetch(self) -> list[dict[str, Any]]:
        api_key = self._api_key()
        app_key = self._app_key()
        if not api_key or not app_key:
            logger.warning("Datadog connector: missing credentials — returning empty payload.")
            return []

        url = f"https://api.{self._site()}/api/v1/monitor?monitor_tags=*&with_downtimes=false&page=0&page_size=50"
        req = urllib.request.Request(url, headers={"DD-API-KEY": api_key, "DD-APPLICATION-KEY": app_key})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"Datadog API error {exc.code}: {exc.reason}") from exc

    def normalize(self, raw: list[dict[str, Any]]) -> list[NormalizedSignal]:
        signals: list[NormalizedSignal] = []
        for monitor in raw:
            overall_state = monitor.get("overall_state", "OK")
            if overall_state == "OK":
                continue
            severity = _SEVERITY_MAP.get(overall_state, "info")
            modified = monitor.get("modified")
            ts = datetime.fromisoformat(modified.replace("Z", "+00:00")) if modified else datetime.now(timezone.utc)
            signals.append(NormalizedSignal(
                signal_type="monitor_alert",
                domain="technical",
                source_type=self.source_type,
                entity_ref=monitor.get("name"),
                severity=severity,
                signal_timestamp=ts,
                summary=f"[{overall_state}] {monitor.get('name', 'Unknown monitor')} — {monitor.get('message', '')[:200]}",
                raw_metadata={"monitor_id": monitor.get("id"), "tags": monitor.get("tags", []), "type": monitor.get("type")},
            ))
        return signals
