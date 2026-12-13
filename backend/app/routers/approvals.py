from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.deps import get_current_user, get_workspace_id, require_boss
from app.models import Approval, Task
from app.schemas.misc import ApprovalOut
from app.services.task_state import transition, InvalidTransition
from app.services.notifications import create_notification
from app.services.audit import record_audit

router = APIRouter(prefix="/approvals", tags=["approvals"])


def _out(a):
    return {
        "id": str(a.id),
        "workspace_id": str(a.workspace_id),
        "project_id": str(a.project_id) if a.project_id else None,
        "task_id": str(a.task_id) if a.task_id else None,
        "approval_type": a.approval_type,
        "status": a.status,
        "requested_by": a.requested_by,
        "decided_by": a.decided_by,
        "decided_at": a.decided_at,
        "reason": a.reason,
        "payload": a.payload or {},
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "updated_at": a.updated_at.isoformat() if a.updated_at else None,
    }


@router.get("")
def list_approvals(status: Optional[str] = None, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    q = db.query(Approval).filter(Approval.workspace_id == workspace_id)
    if status:
        q = q.filter(Approval.status == status)
    total = q.count()
    items = q.order_by(Approval.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [_out(a) for a in items], "total": total, "page": page, "page_size": page_size}


@router.post("/{approval_id}/approve")
def approve(approval_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    a = db.query(Approval).filter(Approval.id == approval_id, Approval.workspace_id == workspace_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Approval not found")
    if a.status != "PENDING":
        raise HTTPException(status_code=400, detail="Approval not pending")
    a.status = "APPROVED"
    a.decided_by = str(current_user.id)
    from datetime import datetime, timezone
    a.decided_at = datetime.now(timezone.utc).isoformat()
    # if linked task, move to RUNNING
    if a.task_id:
        t = db.query(Task).filter(Task.id == a.task_id).first()
        if t and t.status == "WAITING_FOR_APPROVAL":
            try:
                transition(t, "RUNNING")
            except InvalidTransition:
                pass
    db.commit()
    create_notification(db, workspace_id, "Approval approved", f"Approval {a.id} approved.", category="approval", reference_type="approval", reference_id=a.id)
    record_audit(db, workspace_id, "boss", "APPROVAL_APPROVED", actor_id=current_user.id, resource_type="approval", resource_id=a.id)
    return _out(a)


@router.post("/{approval_id}/reject")
def reject(approval_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    a = db.query(Approval).filter(Approval.id == approval_id, Approval.workspace_id == workspace_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Approval not found")
    if a.status != "PENDING":
        raise HTTPException(status_code=400, detail="Approval not pending")
    a.status = "REJECTED"
    a.decided_by = str(current_user.id)
    from datetime import datetime, timezone
    a.decided_at = datetime.now(timezone.utc).isoformat()
    if a.task_id:
        t = db.query(Task).filter(Task.id == a.task_id).first()
        if t and t.status == "WAITING_FOR_APPROVAL":
            try:
                transition(t, "FAILED")
                t.error_code = "APPROVAL_REJECTED"
                t.error_message = "Approval rejected by Boss"
            except InvalidTransition:
                pass
    db.commit()
    create_notification(db, workspace_id, "Approval rejected", f"Approval {a.id} rejected.", level="warning", category="approval", reference_type="approval", reference_id=a.id)
    record_audit(db, workspace_id, "boss", "APPROVAL_REJECTED", actor_id=current_user.id, resource_type="approval", resource_id=a.id)
    return _out(a)


@router.post("")  # create approval request
def create_approval(payload: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    from app.models import Approval as A
    a = A(
        workspace_id=workspace_id,
        project_id=payload.get("project_id"),
        task_id=payload.get("task_id"),
        approval_type=payload.get("approval_type", "generic"),
        status="PENDING",
        requested_by=str(current_user.id),
        payload=payload.get("payload", {}),
    )
    db.add(a)
    db.commit()
    db.refresh(a)
    # if task linked, set task to WAITING_FOR_APPROVAL
    if a.task_id:
        t = db.query(Task).filter(Task.id == a.task_id).first()
        if t and t.status in ("RUNNING", "QUEUED", "CREATED"):
            try:
                # ensure RUNNING first? transition from QUEUED->WAITING not allowed. Allow RUNNING->WAITING
                if t.status != "RUNNING":
                    transition(t, "RUNNING")
                transition(t, "WAITING_FOR_APPROVAL")
                db.commit()
            except InvalidTransition:
                pass
    create_notification(db, workspace_id, "Approval requested", f"Approval requested: {a.approval_type}", level="info", category="approval", reference_type="approval", reference_id=a.id)
    record_audit(db, workspace_id, "boss", "APPROVAL_REQUESTED", actor_id=current_user.id, resource_type="approval", resource_id=a.id)
    return _out(a)
