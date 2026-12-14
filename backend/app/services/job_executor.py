"""Job executor registry for CreatorOS AI.

Maps task types to callable executors. Celery workers use this to run persistent tasks.
"""
from __future__ import annotations

import logging
from typing import Callable, Dict

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Task
from app.services.task_state import transition, can_transition, InvalidTransition

logger = logging.getLogger(__name__)

EXECUTORS: Dict[str, Callable[[Session, Task], dict]] = {}


def register(task_type: str):
    def deco(fn):
        EXECUTORS[task_type] = fn
        return fn
    return deco


def has_executor(task_type: str) -> bool:
    return task_type in EXECUTORS


def run_task(task_id: str) -> dict:
    """Execute a persistent task by id. Returns result dict."""
    db = SessionLocal()
    try:
        task = db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return {"status": "FAILED", "error": "task not found"}
        if task.status not in ("CREATED", "QUEUED", "RETRY_WAIT"):
            return {"status": task.status, "skipped": True}
        # queue -> running
        try:
            if task.status in ("CREATED",):
                transition(task, "QUEUED")
            if task.status == "QUEUED":
                transition(task, "RUNNING")
        except InvalidTransition:
            pass
        from datetime import datetime, timezone
        task.started_at = task.started_at or datetime.now(timezone.utc)
        task.heartbeat_at = datetime.now(timezone.utc)
        db.commit()

        executor = EXECUTORS.get(task.task_type)
        if executor is None:
            task.error_code = "NOT_IMPLEMENTED"
            task.error_message = f"No executor registered for task type {task.task_type}"
            try:
                transition(task, "FAILED")
            except InvalidTransition:
                task.status = "FAILED"
            db.commit()
            return {"status": "FAILED", "error": task.error_message}

        try:
            result = executor(db, task)
            task.output_payload = result or {}
            task.progress = 100
            task.heartbeat_at = datetime.now(timezone.utc)
            try:
                transition(task, "SUCCEEDED")
            except InvalidTransition:
                task.status = "SUCCEEDED"
            task.completed_at = datetime.now(timezone.utc)
            db.commit()
            return {"status": "SUCCEEDED", "result": result}
        except Exception as exc:
            logger.exception("Task %s failed", task_id)
            task.error_code = "EXECUTION_ERROR"
            task.error_message = str(exc)[:2000]
            task.heartbeat_at = datetime.now(timezone.utc)
            if task.retry_count < task.max_retries:
                try:
                    transition(task, "RETRY_WAIT")
                except InvalidTransition:
                    task.status = "RETRY_WAIT"
            else:
                try:
                    transition(task, "FAILED")
                except InvalidTransition:
                    task.status = "FAILED"
                task.completed_at = datetime.now(timezone.utc)
            db.commit()
            return {"status": task.status, "error": task.error_message}
    finally:
        db.close()


def set_progress(task: Task, db: Session, progress: int, message: str | None = None):
    task.progress = max(0, min(100, int(progress)))
    task.heartbeat_at = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
    db.commit()
    if message:
        from app.models import TaskEvent
        db.add(TaskEvent(task_id=task.id, event_type="PROGRESS", actor_type="system", message=message, payload={"progress": task.progress}))
        db.commit()
