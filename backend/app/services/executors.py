"""Concrete task executors registered into the job executor registry."""
from __future__ import annotations

from app.services.job_executor import register
from app.services.researcher import run_research


@register("RESEARCH")
def exec_research(db, task):
    payload = task.input_payload or {}
    query = payload.get("query") or task.title
    research_type = payload.get("research_type", "general")
    days = int(payload.get("days", 30))
    run = run_research(db, str(task.workspace_id), research_type, query, days=days, initiated_by=str(task.agent_id) if task.agent_id else None, project_id=str(task.project_id) if task.project_id else None)
    return {"research_run_id": str(run.id), "status": run.status, "summary": run.summary}


@register("GENERIC_TASK")
def exec_generic(db, task):
    return {"message": "generic task completed", "title": task.title}


@register("HARDWARE_DETECT")
def exec_hardware(db, task):
    from app.services.hardware import detect_all
    return detect_all()
