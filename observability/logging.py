"""observability/logging.py — Structured JSON logging via structlog."""
from __future__ import annotations

import logging
import sys

try:
    import structlog

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(sys.stdout),
        cache_logger_on_first_use=True,
    )

    def get_logger(name: str):
        return structlog.get_logger(name)

except ImportError:
    def get_logger(name: str):  # type: ignore[misc]
        return logging.getLogger(name)


def bind_request_context(run_id: int | None = None, actor: str | None = None, action: str | None = None) -> None:
    try:
        import structlog
        ctx: dict = {}
        if run_id is not None:
            ctx["run_id"] = run_id
        if actor:
            ctx["actor"] = actor
        if action:
            ctx["action"] = action
        structlog.contextvars.bind_contextvars(**ctx)
    except ImportError:
        pass


def clear_request_context() -> None:
    try:
        import structlog
        structlog.contextvars.clear_contextvars()
    except ImportError:
        pass
