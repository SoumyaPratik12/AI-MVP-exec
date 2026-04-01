"""services/scheduler.py — APScheduler jobs for connector sync and recurring runs."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from config.settings import (
    MOCK_MODE,
    SCHEDULER_DAILY_RUN_HOUR,
    SCHEDULER_ENABLED,
    SCHEDULER_HOURLY_CTO_ENABLED,
    SYSTEM_METRICS_PATH,
    PRODUCT_METRICS_PATH,
)

logger = logging.getLogger(__name__)

_scheduler = None


def get_scheduler():
    global _scheduler
    if _scheduler is None:
        try:
            from apscheduler.schedulers.background import BackgroundScheduler
            _scheduler = BackgroundScheduler(timezone="UTC")
        except ImportError:
            logger.warning("APScheduler not installed — scheduler disabled.")
    return _scheduler


def start(app=None) -> None:
    if not SCHEDULER_ENABLED:
        logger.info("Scheduler disabled (SCHEDULER_ENABLED=false).")
        return
    scheduler = get_scheduler()
    if scheduler is None:
        return

    # Connector sync jobs — one per connector, using their configured interval
    _register_connector_jobs(scheduler)

    # Daily executive run at configured hour (UTC)
    scheduler.add_job(
        _run_daily_executive,
        trigger="cron",
        hour=SCHEDULER_DAILY_RUN_HOUR,
        minute=0,
        id="daily_executive_run",
        replace_existing=True,
    )

    # Hourly CTO-heavy operational run (optional)
    if SCHEDULER_HOURLY_CTO_ENABLED:
        scheduler.add_job(
            _run_hourly_cto,
            trigger="interval",
            hours=1,
            id="hourly_cto_run",
            replace_existing=True,
        )

    # Workflow rules evaluation every 15 minutes
    scheduler.add_job(
        _evaluate_workflow_rules,
        trigger="interval",
        minutes=15,
        id="workflow_rules_eval",
        replace_existing=True,
    )

    # Task escalation sweep every 30 minutes
    scheduler.add_job(
        _run_task_escalation,
        trigger="interval",
        minutes=30,
        id="task_escalation_sweep",
        replace_existing=True,
    )

    # Dependency unblock sweep every 15 minutes
    scheduler.add_job(
        _run_dependency_unblock,
        trigger="interval",
        minutes=15,
        id="dependency_unblock_sweep",
        replace_existing=True,
    )

    scheduler.start()
    logger.info("Scheduler started with %d jobs.", len(scheduler.get_jobs()))


def stop() -> None:
    scheduler = get_scheduler()
    if scheduler and scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped.")


def _register_connector_jobs(scheduler) -> None:
    from db.database import SessionLocal
    from db.models import ConnectorState
    from sqlalchemy import select

    try:
        with SessionLocal() as db:
            states = db.scalars(select(ConnectorState)).all()
            for state in states:
                interval = max(5, state.schedule_interval_minutes)
                scheduler.add_job(
                    _sync_connector_job,
                    trigger="interval",
                    minutes=interval,
                    args=[state.name],
                    id=f"connector_sync_{state.name}",
                    replace_existing=True,
                )
                logger.debug("Registered sync job for connector '%s' every %dm.", state.name, interval)
    except Exception as exc:
        logger.error("Failed to register connector jobs: %s", exc)


def _sync_connector_job(connector_name: str) -> None:
    from db.database import SessionLocal
    from services.ingestion import run_connector_sync
    from services.alerts import send_connector_error

    try:
        with SessionLocal() as db:
            count, error = run_connector_sync(db, connector_name)
            if error:
                logger.warning("Connector '%s' sync error: %s", connector_name, error)
                send_connector_error(connector_name, error)
            else:
                logger.info("Connector '%s' synced %d signals.", connector_name, count)
    except Exception as exc:
        logger.error("Connector sync job failed for '%s': %s", connector_name, exc)


def _run_daily_executive() -> None:
    from db.database import SessionLocal
    from services.decision_runner import execute_decision_run
    from db.models import AnalysisRun
    from services.alerts import send_run_digest
    import json

    logger.info("Running scheduled daily executive analysis.")
    try:
        result = execute_decision_run(
            system_metrics_path=SYSTEM_METRICS_PATH,
            product_metrics_path=PRODUCT_METRICS_PATH,
            mock_mode=MOCK_MODE,
            save_artifact=True,
            strategy_profile="balanced",
        )
        with SessionLocal() as db:
            from db.database import Base
            from sqlalchemy import desc, select
            record = AnalysisRun(
                source_type="scheduled_daily",
                status=result.decision.get("status", "PENDING_CEO_APPROVAL"),
                mock_mode=result.mock_mode,
                llm_provider=result.decision["metadata"]["llm_provider"],
                model=result.decision["metadata"]["model"],
                priority=result.decision.get("suggested_priority"),
                system_metrics_path=result.system_metrics_path,
                product_metrics_path=result.product_metrics_path,
                artifact_path=result.artifact_path,
                decision_json=json.dumps(result.decision),
                system_insights_json=json.dumps(result.system_insights),
                product_insights_json=json.dumps(result.product_insights),
            )
            db.add(record)
            db.commit()
            recs = result.decision.get("reports", {}).get("prioritization_matrix", [])
            send_run_digest(record.id, recs, "balanced")
        logger.info("Daily executive run completed.")
    except Exception as exc:
        logger.error("Daily executive run failed: %s", exc)


def _run_hourly_cto() -> None:
    """Lightweight CTO-focused operational run using stability profile."""
    from db.database import SessionLocal
    from services.decision_runner import execute_decision_run
    import json
    from db.models import AnalysisRun

    logger.info("Running scheduled hourly CTO operational analysis.")
    try:
        result = execute_decision_run(
            mock_mode=MOCK_MODE,
            save_artifact=False,
            strategy_profile="stability",
        )
        with SessionLocal() as db:
            record = AnalysisRun(
                source_type="scheduled_cto_hourly",
                status=result.decision.get("status", "PENDING_CEO_APPROVAL"),
                mock_mode=result.mock_mode,
                llm_provider=result.decision["metadata"]["llm_provider"],
                model=result.decision["metadata"]["model"],
                priority=result.decision.get("suggested_priority"),
                system_metrics_path=result.system_metrics_path,
                product_metrics_path=result.product_metrics_path,
                artifact_path=None,
                decision_json=json.dumps(result.decision),
                system_insights_json=json.dumps(result.system_insights),
                product_insights_json=json.dumps(result.product_insights),
            )
            db.add(record)
            db.commit()
        logger.info("Hourly CTO run completed.")
    except Exception as exc:
        logger.error("Hourly CTO run failed: %s", exc)

from services.scheduler_workflow_eval import _evaluate_workflow_rules, _run_task_escalation, _run_dependency_unblock
