"""connectors/hubspot.py — HubSpot CRM connector."""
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

_CHURN_STAGES = {"closedlost", "churned", "cancelled"}
_EXPANSION_STAGES = {"closedwon", "expansion", "upsell"}


@register
class HubSpotConnector(BaseConnector):
    name = "hubspot"
    source_type = "crm"

    def _token(self) -> str:
        return self.config.get("access_token") or os.getenv("HUBSPOT_ACCESS_TOKEN", "")

    def healthcheck(self) -> bool:
        return bool(self._token())

    def fetch(self) -> list[dict[str, Any]]:
        token = self._token()
        if not token:
            logger.warning("HubSpot connector: missing access token — returning empty payload.")
            return []
        url = "https://api.hubapi.com/crm/v3/objects/deals?limit=50&properties=dealname,dealstage,amount,closedate,hs_lastmodifieddate"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode()).get("results", [])
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"HubSpot API error {exc.code}: {exc.reason}") from exc

    def normalize(self, raw: list[dict[str, Any]]) -> list[NormalizedSignal]:
        signals: list[NormalizedSignal] = []
        for deal in raw:
            props = deal.get("properties", {})
            stage = (props.get("dealstage") or "").lower()
            name = props.get("dealname") or "Unknown deal"
            modified = props.get("hs_lastmodifieddate")
            ts = datetime.fromisoformat(modified.replace("Z", "+00:00")) if modified else datetime.now(timezone.utc)

            if stage in _CHURN_STAGES:
                signal_type, severity, domain = "churn_signal", "high", "product"
            elif stage in _EXPANSION_STAGES:
                signal_type, severity, domain = "expansion_signal", "info", "product"
            else:
                continue

            signals.append(NormalizedSignal(
                signal_type=signal_type,
                domain=domain,
                source_type=self.source_type,
                entity_ref=deal.get("id"),
                severity=severity,
                signal_timestamp=ts,
                summary=f"[{signal_type}] {name} — stage: {stage}",
                raw_metadata={"deal_id": deal.get("id"), "stage": stage, "amount": props.get("amount")},
            ))
        return signals
