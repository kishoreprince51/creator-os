from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.deps import get_current_user, get_workspace_id
from app.models import Project, Task, Agent, Approval, Notification, AuditLog
from app.services.redis_health import redis_available
from app.schemas.common import HealthResponse, HealthComponent

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/overview")
def overview(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    total_projects = db.query(func.count(Project.id)).filter(Project.workspace_id == workspace_id).scalar() or 0
    active_projects = db.query(func.count(Project.id)).filter(Project.workspace_id == workspace_id, Project.status.in_(["PLANNING", "RESEARCHING", "IN_PRODUCTION", "AWAITING_APPROVAL"])).scalar() or 0
    completed_projects = db.query(func.count(Project.id)).filter(Project.workspace_id == workspace_id, Project.status == "COMPLETED").scalar() or 0
    failed_projects = db.query(func.count(Project.id)).filter(Project.workspace_id == workspace_id, Project.status == "FAILED").scalar() or 0
    running_tasks = db.query(func.count(Task.id)).filter(Task.workspace_id == workspace_id, Task.status == "RUNNING").scalar() or 0
    pending_approvals = db.query(func.count(Approval.id)).filter(Approval.workspace_id == workspace_id, Approval.status == "PENDING").scalar() or 0
    registered_agents = db.query(func.count(Agent.id)).filter(Agent.workspace_id == workspace_id).scalar() or 0
    active_agents = db.query(func.count(Agent.id)).filter(Agent.workspace_id == workspace_id, Agent.status == "ACTIVE").scalar() or 0

    recent_activity = db.query(AuditLog).filter(AuditLog.workspace_id == workspace_id).order_by(AuditLog.created_at.desc()).limit(10).all()
    activity = [{"id": str(a.id), "action": a.action, "actor_type": a.actor_type, "outcome": a.outcome, "created_at": a.created_at.isoformat() if a.created_at else None} for a in recent_activity]

    return {
        "total_projects": total_projects,
        "active_projects": active_projects,
        "completed_projects": completed_projects,
        "failed_projects": failed_projects,
        "running_tasks": running_tasks,
        "pending_approvals": pending_approvals,
        "registered_agents": registered_agents,
        "active_agents": active_agents,
        "recent_activity": activity,
    }


@router.get("/activity")
def activity(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), limit: int = 50, offset: int = 0):
    q = db.query(AuditLog).filter(AuditLog.workspace_id == workspace_id).order_by(AuditLog.created_at.desc())
    total = q.count()
    items = q.offset(offset).limit(limit).all()
    return {"items": [{"id": str(a.id), "action": a.action, "actor_type": a.actor_type, "actor_id": a.actor_id, "resource_type": a.resource_type, "resource_id": a.resource_id, "outcome": a.outcome, "details": a.details, "created_at": a.created_at.isoformat() if a.created_at else None} for a in items], "total": total}


@router.get("/health", response_model=HealthResponse)
def health(db: Session = Depends(get_db)):
    components = []
    # db
    try:
        db.execute(__import__("sqlalchemy").text("SELECT 1"))
        components.append(HealthComponent(name="database", status="healthy"))
    except Exception as e:
        components.append(HealthComponent(name="database", status="unhealthy", detail=str(e)))
    # redis
    components.append(HealthComponent(name="redis", status="healthy" if redis_available() else "unhealthy"))
    # worker: check celery? just report unknown/healthy if redis up
    worker_status = "healthy" if redis_available() else "degraded"
    components.append(HealthComponent(name="worker", status=worker_status))
    # agent: manager active?
    try:
        from app.models import Agent
        mgr = db.query(Agent).filter(Agent.agent_key == "manager", Agent.status == "ACTIVE").first()
        components.append(HealthComponent(name="agent", status="healthy" if mgr else "degraded"))
    except Exception as e:
        components.append(HealthComponent(name="agent", status="unhealthy", detail=str(e)))
    overall = "healthy" if all(c.status == "healthy" for c in components) else "degraded"
    return HealthResponse(status=overall, components=components)
