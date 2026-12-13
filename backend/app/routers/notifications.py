from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.deps import get_current_user, get_workspace_id
from app.models import Notification

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_notifications(unread_only: bool = False, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    q = db.query(Notification).filter(Notification.workspace_id == workspace_id)
    if unread_only:
        q = q.filter(Notification.read == False)
    total = q.count()
    items = q.order_by(Notification.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [{"id": str(n.id), "workspace_id": str(n.workspace_id), "title": n.title, "message": n.message, "level": n.level, "category": n.category, "read": n.read, "reference_type": n.reference_type, "reference_id": n.reference_id, "created_at": n.created_at.isoformat() if n.created_at else None} for n in items], "total": total, "page": page, "page_size": page_size, "unread_count": db.query(Notification).filter(Notification.workspace_id == workspace_id, Notification.read == False).count()}


@router.post("/{notification_id}/read")
def mark_read(notification_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    n = db.query(Notification).filter(Notification.id == notification_id, Notification.workspace_id == workspace_id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.read = True
    db.commit()
    return {"message": "read"}


@router.post("/read-all")
def read_all(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    db.query(Notification).filter(Notification.workspace_id == workspace_id, Notification.read == False).update({"read": True})
    db.commit()
    return {"message": "all read"}
