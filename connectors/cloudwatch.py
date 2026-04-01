"""connectors/cloudwatch.py — AWS CloudWatch connector via boto3-style REST fallback."""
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


def _try_boto3(region: str) -> list[dict[str, Any]] | None:
    try:
        import boto3  # type: ignore
        client = boto3.client("cloudwatch", region_name=region)
        paginator = client.get_paginator("describe_alarms")
        alarms: list[dict[str, Any]] = []
        for page in paginator.paginate(StateValue="ALARM"):
            alarms.extend(page.get("MetricAlarms", []))
        return alarms
    except Exception:
        return None


@register
class CloudWatchConnector(BaseConnector):
    name = "cloudwatch"
    source_type = "cloud_metrics"

    def _region(self) -> str:
        return self.config.get("region") or os.getenv("CLOUDWATCH_REGION", "us-east-1")

    def healthcheck(self) -> bool:
        try:
            import boto3  # type: ignore  # noqa: F401
            return True
        except ImportError:
            return False

    def fetch(self) -> list[dict[str, Any]]:
        alarms = _try_boto3(self._region())
        if alarms is None:
            logger.warning("CloudWatch connector: boto3 unavailable or no credentials — returning empty payload.")
            return []
        return alarms

    def normalize(self, raw: list[dict[str, Any]]) -> list[NormalizedSignal]:
        signals: list[NormalizedSignal] = []
        for alarm in raw:
            name = alarm.get("AlarmName", "Unknown alarm")
            namespace = alarm.get("Namespace", "")
            reason = alarm.get("StateReason", "")
            updated = alarm.get("StateUpdatedTimestamp")
            ts = updated if isinstance(updated, datetime) else datetime.now(timezone.utc)

            is_cost = "billing" in namespace.lower() or "cost" in name.lower()
            signal_type = "cost_anomaly" if is_cost else "cloud_alarm"
            severity = "high" if is_cost else "medium"

            signals.append(NormalizedSignal(
                signal_type=signal_type,
                domain="technical",
                source_type=self.source_type,
                entity_ref=name,
                severity=severity,
                signal_timestamp=ts,
                summary=f"[{signal_type}] {name}: {reason[:200]}",
                raw_metadata={"namespace": namespace, "metric": alarm.get("MetricName"), "dimensions": alarm.get("Dimensions", [])},
            ))
        return signals
