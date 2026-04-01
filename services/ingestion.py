"""services/ingestion.py — Run a connector, persist signals, update connector state."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from connectors.base import NormalizedSignal
from connectors import registry
from db.models import ConnectorState, IngestedSignal

logger = logging.getLogger(__name__)


def run_connector_sync(db: Session, connector_name: str) -> tuple[int, str | None]:
    """
    Run a named connector sync:
    1. Load connector config from DB
    2. Instantiate connector via registry
    3. Fetch + normalize signals
    4. Persist IngestedSignal rows
    5. Update ConnectorState

    Returns (signal_count, error_message).
    """
    from sqlalchemy import select

    state: ConnectorState | None = db.scalar(select(ConnectorState).where(ConnectorState.name == connector_name))
    if state is None:
        return 0, f"Connector '{connector_name}' not found in DB."

    config = _load_json(state.config_json)
    connector = registry.get(connector_name, config)

    if connector is None:
        # No real implementation registered — mark as simulated sync
        state.status = "healthy"
        state.last_synced_at = datetime.now(timezone.utc)
        state.last_error = None
        db.add(state)
        db.commit()
        return 0, None

    signals, error = connector.run()

    if error:
        state.status = "error"
        state.last_error = error
    else:
        state.status = "healthy"
        state.last_error = None

    state.last_synced_at = datetime.now(timezone.utc)
    db.add(state)

    for signal in signals:
        _persist_signal(db, connector_name, signal)

    db.commit()
    return len(signals), error


def _persist_signal(db: Session, connector_name: str, signal: NormalizedSignal) -> None:
    db.add(IngestedSignal(
        connector_name=connector_name,
        signal_type=signal.signal_type,
        domain=signal.domain,
        source_type=signal.source_type,
        entity_ref=signal.entity_ref,
        severity=signal.severity,
        signal_timestamp=signal.signal_timestamp,
        summary=signal.summary,
        raw_metadata_json=json.dumps(signal.raw_metadata),
    ))


def _load_json(text: str) -> dict:
    try:
        return json.loads(text)
    except Exception:
        return {}
