from sqlalchemy.orm import Session
from app.models import AuditLog
from app.models.base import new_uuid


def record_audit(db: Session, workspace_id: str, actor_type: str, action: str,
                 actor_id=None, resource_type=None, resource_id=None,
                 outcome="SUCCESS", ip_address=None, details=None):
    log = AuditLog(
        id=new_uuid(),
        workspace_id=workspace_id,
        actor_type=actor_type,
        actor_id=str(actor_id) if actor_id is not None else None,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        outcome=outcome,
        ip_address=ip_address,
        details=details or {},
    )
    db.add(log)
    db.commit()
    return log
