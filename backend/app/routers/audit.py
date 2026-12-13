from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.deps import get_current_user, get_workspace_id
from app.models import AuditLog

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("")
def list_audit_logs(action: Optional[str] = None, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    q = db.query(AuditLog).filter(AuditLog.workspace_id == workspace_id)
    if action:
        q = q.filter(AuditLog.action == action)
    total = q.count()
    items = q.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [{"id": str(a.id), "workspace_id": str(a.workspace_id), "actor_type": a.actor_type, "actor_id": a.actor_id, "action": a.action, "resource_type": a.resource_type, "resource_id": a.resource_id, "outcome": a.outcome, "details": a.details or {}, "created_at": a.created_at.isoformat() if a.created_at else None} for a in items], "total": total, "page": page, "page_size": page_size}
