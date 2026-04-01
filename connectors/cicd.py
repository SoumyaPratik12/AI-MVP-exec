"""connectors/cicd.py — Generic CI/CD connector (GitHub Actions / GitLab CI compatible)."""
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
class CiCdConnector(BaseConnector):
    name = "cicd"
    source_type = "delivery"

    def _url(self) -> str:
        return (self.config.get("url") or os.getenv("CICD_URL", "")).rstrip("/")

    def _token(self) -> str:
        return self.config.get("token") or os.getenv("CICD_TOKEN", "")

    def healthcheck(self) -> bool:
        return bool(self._url() and self._token())

    def fetch(self) -> list[dict[str, Any]]:
        url = self._url()
        token = self._token()
        if not url or not token:
            logger.warning("CI/CD connector: missing credentials — returning empty payload.")
            return []
        # Expects a JSON array of pipeline run objects at the configured URL
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode())
                return data if isinstance(data, list) else data.get("workflow_runs", data.get("pipelines", []))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"CI/CD API error {exc.code}: {exc.reason}") from exc

    def normalize(self, raw: list[dict[str, Any]]) -> list[NormalizedSignal]:
        signals: list[NormalizedSignal] = []
        for run in raw[:50]:
            conclusion = (run.get("conclusion") or run.get("status") or "").lower()
            name = run.get("name") or run.get("pipeline_name") or "pipeline"
            created = run.get("created_at") or run.get("started_at")
            ts = datetime.fromisoformat(created.replace("Z", "+00:00")) if created else datetime.now(timezone.utc)

            if conclusion in {"failure", "failed"}:
                signal_type, severity = "pipeline_failure", "high"
            elif conclusion in {"cancelled", "timed_out"}:
                signal_type, severity = "pipeline_instability", "medium"
            else:
                continue  # skip successful runs

            signals.append(NormalizedSignal(
                signal_type=signal_type,
                domain="technical",
                source_type=self.source_type,
                entity_ref=name,
                severity=severity,
                signal_timestamp=ts,
                summary=f"[{signal_type}] {name} — conclusion: {conclusion}",
                raw_metadata={"run_id": run.get("id"), "branch": run.get("head_branch", run.get("ref", "")), "conclusion": conclusion},
            ))
        return signals
