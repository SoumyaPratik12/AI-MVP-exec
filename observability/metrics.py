"""observability/metrics.py — Prometheus metrics via prometheus-fastapi-instrumentator."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fastapi import FastAPI


def instrument_app(app: "FastAPI") -> None:
    """Attach Prometheus instrumentation to the FastAPI app. Exposes /metrics."""
    try:
        from prometheus_fastapi_instrumentator import Instrumentator
        Instrumentator(
            should_group_status_codes=True,
            should_ignore_untemplated=True,
            excluded_handlers=["/metrics", "/health"],
        ).instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
    except ImportError:
        pass  # prometheus-fastapi-instrumentator not installed — skip silently
