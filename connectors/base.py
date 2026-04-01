"""connectors/base.py — Abstract base for all source connectors."""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


class NormalizedSignal:
    __slots__ = ("signal_type", "domain", "source_type", "entity_ref", "severity", "signal_timestamp", "summary", "raw_metadata")

    def __init__(
        self,
        *,
        signal_type: str,
        domain: str,
        source_type: str,
        entity_ref: str | None = None,
        severity: str = "info",
        signal_timestamp: datetime | None = None,
        summary: str,
        raw_metadata: dict[str, Any] | None = None,
    ) -> None:
        self.signal_type = signal_type
        self.domain = domain
        self.source_type = source_type
        self.entity_ref = entity_ref
        self.severity = severity
        self.signal_timestamp = signal_timestamp or datetime.now(timezone.utc)
        self.summary = summary
        self.raw_metadata = raw_metadata or {}


class BaseConnector(ABC):
    name: str
    source_type: str

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config

    @abstractmethod
    def fetch(self) -> list[dict[str, Any]]:
        """Fetch raw payloads from the source. Returns list of raw dicts."""

    @abstractmethod
    def normalize(self, raw: list[dict[str, Any]]) -> list[NormalizedSignal]:
        """Normalize raw payloads into NormalizedSignal objects."""

    def healthcheck(self) -> bool:
        """Return True if the source is reachable. Override for real checks."""
        return True

    def run(self) -> tuple[list[NormalizedSignal], str | None]:
        """Fetch + normalize with error capture. Returns (signals, error_message)."""
        try:
            raw = self.fetch()
            signals = self.normalize(raw)
            logger.info("%s: fetched %d signals", self.name, len(signals))
            return signals, None
        except Exception as exc:
            logger.error("%s connector failed: %s", self.name, exc)
            return [], str(exc)
