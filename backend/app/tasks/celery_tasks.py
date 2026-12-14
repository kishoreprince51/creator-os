"""Celery task definitions for CreatorOS AI."""
from __future__ import annotations

from app.celery_app import celery_app
from app.services.job_executor import run_task


@celery_app.task(name="creatoros.execute_task", bind=True, max_retries=3)
def execute_task(self, task_id: str):
    result = run_task(task_id)
    if result.get("status") in ("RETRY_WAIT",):
        # schedule retry with backoff
        try:
            self.retry(countdown=2 ** (result.get("retry_count", 0) + 1), max_retries=3)
        except Exception:
            pass
    return result


@celery_app.task(name="creatoros.health_check")
def health_check():
    return {"status": "ok", "worker": "creatoros"}
