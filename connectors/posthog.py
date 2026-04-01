"""connectors/posthog.py — PostHog product analytics connector."""
from __future__ import annotations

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


@register
class PostHogConnector(BaseConnector):
    name = "posthog"
    source_type = "product_analytics"

    def _api_key(self) -> str:
        return self.config.get("api_key") or os.getenv("POSTHOG_API_KEY", "")

    def _host(self) -> str:
        return (self.config.get("host") or os.getenv("POSTHOG_HOST", "https://app.posthog.com")).rstrip("/")

    def _project_id(self) -> str:
        return str(self.config.get("project_id") or os.getenv("POSTHOG_PROJECT_ID", ""))

    def healthcheck(self) -> bool:
        return bool(self._api_key() and self._project_id())

    def fetch(self) -> list[dict[str, Any]]:
        api_key = self._api_key()
        project_id = self._project_id()
        if not api_key or not project_id:
            logger.warning("PostHog connector: missing credentials — returning empty payload.")
            return []

        url = f"{self._host()}/api/projects/{project_id}/insights/?insight=TRENDS&limit=25"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {api_key}"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode())
                return data.get("results", [])
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"PostHog API error {exc.code}: {exc.reason}") from exc

    def normalize(self, raw: list[dict[str, Any]]) -> list[NormalizedSignal]:
        signals: list[NormalizedSignal] = []
        for insight in raw:
            name = insight.get("name") or insight.get("derived_name") or "Unknown insight"
            last_modified = insight.get("last_modified_at")
            ts = datetime.fromisoformat(last_modified.replace("Z", "+00:00")) if last_modified else datetime.now(timezone.utc)

            # Detect declining trends from result series
            result = insight.get("result") or []
            declining = False
            if isinstance(result, list) and len(result) > 0:
                series = result[0]
                data_points = series.get("data", []) if isinstance(series, dict) else []
                if len(data_points) >= 2 and data_points[-1] < data_points[-2] * 0.85:
                    declining = True

            severity = "high" if declining else "info"
            summary = f"{'[DECLINING] ' if declining else ''}{name}"
            if insight.get("description"):
                summary += f" — {insight['description'][:150]}"

            signals.append(NormalizedSignal(
                signal_type="product_trend",
                domain="product",
                source_type=self.source_type,
                entity_ref=name,
                severity=severity,
                signal_timestamp=ts,
                summary=summary,
                raw_metadata={"insight_id": insight.get("id"), "tags": insight.get("tags", []), "filters": insight.get("filters", {})},
            ))
        return signals
