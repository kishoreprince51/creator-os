from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional, List

from app.database import get_db
from app.deps import get_current_user, get_workspace_id, require_boss
from app.models import Task, TaskEvent, task_dependencies
from app.schemas.task import TaskCreate, TaskOut, TaskEventOut
from app.services.task_state import transition, can_transition, InvalidTransition
from app.services.notifications import create_notification
from app.services.audit import record_audit
from app.services.retry_policy import is_retryable

router = APIRouter(prefix="/tasks", tags=["tasks"])


def _task_out(t):
    return TaskOut(
        id=str(t.id),
        workspace_id=str(t.workspace_id),
        project_id=str(t.project_id) if t.project_id else None,
        parent_task_id=str(t.parent_task_id) if t.parent_task_id else None,
        agent_id=str(t.agent_id) if t.agent_id else None,
        task_type=t.task_type,
        title=t.title,
        description=t.description,
        input_payload=t.input_payload or {},
        output_payload=t.output_payload or {},
        status=t.status,
        priority=t.priority,
        idempotency_key=t.idempotency_key,
        retry_count=t.retry_count,
        max_retries=t.max_retries,
        progress=t.progress or 0,
        heartbeat_at=t.heartbeat_at,
        scheduled_at=t.scheduled_at,
        started_at=t.started_at,
        completed_at=t.completed_at,
        error_code=t.error_code,
        error_message=t.error_message,
        created_at=t.created_at,
        updated_at=t.updated_at,
    )


@router.get("")
def list_tasks(status: Optional[str] = None, agent_id: Optional[str] = None, project_id: Optional[str] = None, task_type: Optional[str] = None, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    q = db.query(Task).filter(Task.workspace_id == workspace_id)
    if status:
        q = q.filter(Task.status == status)
    if agent_id:
        q = q.filter(Task.agent_id == agent_id)
    if project_id:
        q = q.filter(Task.project_id == project_id)
    if task_type:
        q = q.filter(Task.task_type == task_type)
    total = q.count()
    items = q.order_by(Task.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [_task_out(t).model_dump(mode="json") for t in items], "total": total, "page": page, "page_size": page_size}


@router.post("")
def create_task(payload: TaskCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    # idempotency
    if payload.idempotency_key:
        existing = db.query(Task).filter(Task.workspace_id == workspace_id, Task.idempotency_key == payload.idempotency_key).first()
        if existing:
            return _task_out(existing).model_dump(mode="json")
    task = Task(
        workspace_id=workspace_id,
        project_id=payload.project_id,
        agent_id=payload.agent_id,
        task_type=payload.task_type,
        title=payload.title,
        description=payload.description,
        input_payload=payload.input_payload,
        priority=payload.priority,
        idempotency_key=payload.idempotency_key,
        max_retries=payload.max_retries,
        status="CREATED",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    # dependencies
    for dep_id in payload.depends_on:
        dep_task = db.query(Task).filter(Task.id == dep_id, Task.workspace_id == workspace_id).first()
        if dep_task:
            db.execute(task_dependencies.insert().values(task_id=task.id, depends_on_task_id=dep_task.id))
    db.commit()
    # event
    ev = TaskEvent(task_id=task.id, event_type="CREATED", actor_type="boss", actor_id=str(current_user.id), message="Task created")
    db.add(ev)
    db.commit()
    create_notification(db, workspace_id, "Task created", f"Task '{task.title}' created.", category="task", reference_type="task", reference_id=task.id)
    record_audit(db, workspace_id, "boss", "TASK_CREATED", actor_id=current_user.id, resource_type="task", resource_id=task.id)
    return _task_out(task).model_dump(mode="json")


@router.get("/{task_id}")
def get_task(task_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    t = db.query(Task).filter(Task.id == task_id, Task.workspace_id == workspace_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    events = db.query(TaskEvent).filter(TaskEvent.task_id == task_id).order_by(TaskEvent.created_at.asc()).all()
    out = _task_out(t).model_dump(mode="json")
    out["events"] = [{"id": str(e.id), "task_id": str(e.task_id), "event_type": e.event_type, "actor_type": e.actor_type, "actor_id": e.actor_id, "message": e.message, "payload": e.payload or {}, "created_at": e.created_at.isoformat() if e.created_at else None} for e in events]
    out["dependencies"] = [str(d.id) for d in t.dependencies]
    return out


@router.get("/{task_id}/progress")
def task_progress(task_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    t = db.query(Task).filter(Task.id == task_id, Task.workspace_id == workspace_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"task_id": str(t.id), "status": t.status, "progress": t.progress or 0, "heartbeat_at": t.heartbeat_at.isoformat() if t.heartbeat_at else None, "error_code": t.error_code, "error_message": t.error_message}


@router.post("/{task_id}/cancel")
def cancel_task(task_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    t = db.query(Task).filter(Task.id == task_id, Task.workspace_id == workspace_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    if t.status in ("SUCCEEDED", "CANCELLED"):
        raise HTTPException(status_code=400, detail="Cannot cancel task in current state")
    try:
        transition(t, "CANCELLED")
    except InvalidTransition as e:
        raise HTTPException(status_code=400, detail=str(e))
    t.error_code = "CANCELLED"
    t.error_message = "Cancelled by Boss"
    from datetime import datetime, timezone
    t.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.add(TaskEvent(task_id=t.id, event_type="CANCELLED", actor_type="boss", actor_id=str(current_user.id), message="Task cancelled"))
    db.commit()
    create_notification(db, workspace_id, "Task cancelled", f"Task '{t.title}' cancelled.", level="warning", category="task", reference_type="task", reference_id=t.id)
    record_audit(db, workspace_id, "boss", "TASK_CANCELLED", actor_id=current_user.id, resource_type="task", resource_id=t.id)
    return _task_out(t).model_dump(mode="json")


@router.post("/{task_id}/retry")
def retry_task(task_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    t = db.query(Task).filter(Task.id == task_id, Task.workspace_id == workspace_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    if t.status not in ("FAILED", "BLOCKED"):
        raise HTTPException(status_code=400, detail="Only failed/blocked tasks can be retried")
    if t.retry_count >= t.max_retries:
        raise HTTPException(status_code=400, detail="Max retries exceeded")
    if not is_retryable(t.error_code, t.error_message):
        raise HTTPException(status_code=400, detail="Error not retryable")
    try:
        transition(t, "QUEUED")
    except InvalidTransition as e:
        raise HTTPException(status_code=400, detail=str(e))
    t.retry_count += 1
    t.error_code = None
    t.error_message = None
    db.commit()
    db.add(TaskEvent(task_id=t.id, event_type="RETRIED", actor_type="boss", actor_id=str(current_user.id), message=f"Retry {t.retry_count}"))
    db.commit()
    record_audit(db, workspace_id, "boss", "TASK_RETRIED", actor_id=current_user.id, resource_type="task", resource_id=t.id)
    return _task_out(t).model_dump(mode="json")
