from sqlalchemy.orm import Session
from app.models import Notification
from app.models.base import new_uuid


def create_notification(db: Session, workspace_id: str, title: str, message=None,
                        level="info", category=None, user_id=None,
                        reference_type=None, reference_id=None):
    n = Notification(
        id=new_uuid(),
        workspace_id=workspace_id,
        user_id=user_id,
        title=title,
        message=message,
        level=level,
        category=category,
        reference_type=reference_type,
        reference_id=str(reference_id) if reference_id is not None else None,
    )
    db.add(n)
    db.commit()
    db.refresh(n)
    return n
