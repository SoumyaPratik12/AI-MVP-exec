import logging

logger = logging.getLogger(__name__)


def _evaluate_workflow_rules() -> None:
    """Periodic job to evaluate all enabled workflow rules."""
    from db.database import SessionLocal
    from services.workflow_engine import evaluate_rules

    logger.info("Running workflow rules evaluation.")
    try:
        with SessionLocal() as db:
            executions = evaluate_rules(db)
            logger.info("Workflow rules eval complete: %d executions", len(executions))
    except Exception as exc:
        logger.error("Workflow rules eval failed: %s", exc)


def _run_task_escalation() -> None:
    """Periodic job to escalate overdue tasks."""
    from db.database import SessionLocal
    from services.task_lifecycle import run_escalation_sweep

    logger.info("Running task escalation sweep.")
    try:
        with SessionLocal() as db:
            actions = run_escalation_sweep(db)
            if actions:
                logger.info("Escalated %d tasks.", len(actions))
    except Exception as exc:
        logger.error("Task escalation sweep failed: %s", exc)


def _run_dependency_unblock() -> None:
    """Periodic job to unblock tasks whose dependencies are complete."""
    from db.database import SessionLocal
    from services.task_lifecycle import resolve_blocked_tasks

    logger.info("Running dependency unblock sweep.")
    try:
        with SessionLocal() as db:
            unblocked = resolve_blocked_tasks(db)
            if unblocked:
                logger.info("Unblocked tasks: %s", unblocked)
    except Exception as exc:
        logger.error("Dependency unblock sweep failed: %s", exc)
