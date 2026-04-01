"""services/task_lifecycle.py — Task escalation, overdue detection, dependency resolution."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from db.models import AuditLog, Initiative, TaskItem, _utc_now

logger = logging.getLogger(__name__)

_ESCALATION_LADDER = ["MANAGER", "DIRECTOR", "VP", "CTO", "CEO"]

# Hours overdue before each escalation step
_ESCALATION_THRESHOLDS = {
    "MANAGER": 24,
    "DIRECTOR": 48,
    "VP": 72,
    "CTO": 96,
    "CEO": 120,
}


def run_escalation_sweep(db: Session) -> list[dict[str, Any]]:
    """
    Scan all open/in-progress tasks for overdue + blocked conditions.
    Escalate as needed and return a log of actions taken.
    """
    now = _utc_now()
    tasks = db.scalars(
        select(TaskItem).where(TaskItem.status.in_(["OPEN", "IN_PROGRESS"]))
    ).all()

    actions: list[dict[str, Any]] = []
    for task in tasks:
        result = _process_task(db, task, now)
        if result:
            actions.append(result)

    if actions:
        db.commit()
    return actions


def append_activity(task: TaskItem, event: str, actor: str = "system", detail: str = "") -> None:
    """Append an entry to task.activity_log_json."""
    log: list[dict] = json.loads(task.activity_log_json or "[]")
    log.append({
        "ts": _utc_now().isoformat(),
        "actor": actor,
        "event": event,
        "detail": detail,
    })
    task.activity_log_json = json.dumps(log)


def resolve_blocked_tasks(db: Session) -> list[int]:
    """
    Check tasks whose dependencies are all completed; unblock them.
    Returns list of unblocked task IDs.
    """
    unblocked: list[int] = []
    blocked_tasks = db.scalars(
        select(TaskItem).where(TaskItem.blocked == True)  # noqa: E712
    ).all()

    for task in blocked_tasks:
        dep_ids: list[int] = json.loads(task.dependencies_json or "[]")
        if not dep_ids:
            task.blocked = False
            task.blocked_reason = None
            append_activity(task, "UNBLOCKED", detail="No dependencies found")
            db.add(task)
            unblocked.append(task.id)
            continue

        deps = db.scalars(select(TaskItem).where(TaskItem.id.in_(dep_ids))).all()
        all_done = all(d.status in ("COMPLETED", "ARCHIVED") for d in deps)
        if all_done:
            task.blocked = False
            task.blocked_reason = None
            append_activity(task, "UNBLOCKED", detail="All dependencies completed")
            db.add(task)
            unblocked.append(task.id)

    if unblocked:
        db.commit()
    return unblocked


def get_task_dependency_graph(db: Session, task_id: int) -> dict[str, Any]:
    """
    Return a dependency graph rooted at task_id.
    Nodes: {id, title, status, blocked}
    Edges: {from_id, to_id, type: "depends_on"}
    """
    visited: set[int] = set()
    nodes: list[dict] = []
    edges: list[dict] = []

    def _walk(tid: int) -> None:
        if tid in visited:
            return
        visited.add(tid)
        task = db.get(TaskItem, tid)
        if task is None:
            return
        nodes.append({"id": task.id, "title": task.title, "status": task.status,
                      "blocked": task.blocked, "priority": task.priority})
        dep_ids: list[int] = json.loads(task.dependencies_json or "[]")
        for dep_id in dep_ids:
            edges.append({"from_id": tid, "to_id": dep_id, "type": "depends_on"})
            _walk(dep_id)

    _walk(task_id)
    return {"root_task_id": task_id, "nodes": nodes, "edges": edges}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _process_task(db: Session, task: TaskItem, now: datetime) -> dict[str, Any] | None:
    if task.due_at is None:
        return None

    due_at = task.due_at
    if due_at.tzinfo is None:
        due_at = due_at.replace(tzinfo=timezone.utc)

    if now <= due_at:
        return None  # not overdue

    hours_overdue = (now - due_at).total_seconds() / 3600
    current_level = task.escalation_level or ""
    next_level = _next_escalation_level(current_level, hours_overdue)

    if next_level is None or next_level == current_level:
        return None

    task.escalated = True
    task.escalation_level = next_level
    append_activity(task, "ESCALATED", detail=f"Overdue {hours_overdue:.1f}h → escalated to {next_level}")
    db.add(task)

    db.add(AuditLog(
        actor="task_lifecycle", actor_role="SYSTEM",
        action="TASK_ESCALATED", entity_type="task_item", entity_id=task.id,
        details_json=json.dumps({
            "hours_overdue": round(hours_overdue, 1),
            "escalation_level": next_level,
            "title": task.title,
        }),
    ))

    return {"task_id": task.id, "title": task.title,
            "hours_overdue": round(hours_overdue, 1), "escalated_to": next_level}


def _next_escalation_level(current: str, hours_overdue: float) -> str | None:
    for level in _ESCALATION_LADDER:
        threshold = _ESCALATION_THRESHOLDS[level]
        if hours_overdue >= threshold:
            if _ESCALATION_LADDER.index(level) > (_ESCALATION_LADDER.index(current) if current in _ESCALATION_LADDER else -1):
                return level
    return None
