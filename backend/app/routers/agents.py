from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, get_workspace_id, require_boss
from app.models import Agent, AgentCapability, AgentPermission, AgentRun, Task, TaskEvent
from app.services.audit import record_audit
from app.services.notifications import create_notification

router = APIRouter(prefix="/agents", tags=["agents"])


def _agent_out(a):
    return {
        "id": str(a.id),
        "workspace_id": str(a.workspace_id),
        "agent_key": a.agent_key,
        "name": a.name,
        "description": a.description,
        "version": a.version,
        "status": a.status,
        "health_status": a.health_status,
        "capabilities": [c.capability for c in a.capabilities],
        "permissions": [p.permission for p in a.permissions],
        "current_task_id": str(a.current_task_id) if a.current_task_id else None,
        "last_execution_at": a.last_execution_at,
        "config": a.config or {},
    }


@router.get("")
def list_agents(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    agents = db.query(Agent).filter(Agent.workspace_id == workspace_id).all()
    return [_agent_out(a) for a in agents]


@router.get("/{agent_id}")
def get_agent(agent_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    a = db.query(Agent).filter(Agent.id == agent_id, Agent.workspace_id == workspace_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Agent not found")
    return _agent_out(a)


@router.get("/{agent_id}/activity")
def agent_activity(agent_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    """Real assignments, outputs, failures and task events for one agent."""
    a = db.query(Agent).filter(Agent.id == agent_id, Agent.workspace_id == workspace_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Agent not found")
    tasks = db.query(Task).filter(Task.workspace_id == workspace_id, Task.agent_id == a.id).order_by(Task.created_at.desc()).limit(15).all()
    task_ids = [t.id for t in tasks]
    events = db.query(TaskEvent).filter(TaskEvent.task_id.in_(task_ids)).order_by(TaskEvent.created_at.desc()).limit(30).all() if task_ids else []
    runs = db.query(AgentRun).filter(AgentRun.agent_id == a.id).order_by(AgentRun.created_at.desc()).limit(15).all()
    return {
        "agent": _agent_out(a),
        "tasks": [{"id": str(t.id), "title": t.title, "task_type": t.task_type, "status": t.status,
                   "progress": t.progress or 0, "error_code": t.error_code, "error_message": t.error_message,
                   "project_id": str(t.project_id) if t.project_id else None,
                   "output_payload": t.output_payload or {},
                   "created_at": t.created_at.isoformat() if t.created_at else None,
                   "completed_at": t.completed_at.isoformat() if t.completed_at else None} for t in tasks],
        "events": [{"id": str(e.id), "task_id": str(e.task_id), "event_type": e.event_type,
                    "actor_type": e.actor_type, "message": e.message,
                    "created_at": e.created_at.isoformat() if e.created_at else None} for e in events],
        "runs": [{"id": str(r.id), "status": r.status, "task_id": str(r.task_id) if r.task_id else None,
                  "error_message": r.error_message,
                  "output_payload": r.output_payload or {},
                  "started_at": r.started_at, "completed_at": r.completed_at} for r in runs],
    }


@router.post("/{agent_id}/activate")
def activate_agent(agent_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    a = db.query(Agent).filter(Agent.id == agent_id, Agent.workspace_id == workspace_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Agent not found")
    # only allow activating implemented agents? Manager is implemented; others remain inactive by design but Boss can toggle.
    # We allow toggle but warn: non-manager agents have no implementation; activation alone won't execute tasks.
    a.status = "ACTIVE"
    a.health_status = "HEALTHY"
    db.commit()
    record_audit(db, workspace_id, "boss", "AGENT_ACTIVATED", actor_id=current_user.id, resource_type="agent", resource_id=a.id)
    create_notification(db, workspace_id, "Agent activated", f"{a.name} activated.", category="agent", reference_type="agent", reference_id=a.id)
    return _agent_out(a)


@router.post("/{agent_id}/deactivate")
def deactivate_agent(agent_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    a = db.query(Agent).filter(Agent.id == agent_id, Agent.workspace_id == workspace_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Agent not found")
    a.status = "INACTIVE"
    a.health_status = "UNKNOWN"
    db.commit()
    record_audit(db, workspace_id, "boss", "AGENT_DEACTIVATED", actor_id=current_user.id, resource_type="agent", resource_id=a.id)
    create_notification(db, workspace_id, "Agent deactivated", f"{a.name} deactivated.", category="agent", reference_type="agent", reference_id=a.id)
    return _agent_out(a)


@router.post("/pause-all")
def pause_all(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    agents = db.query(Agent).filter(Agent.workspace_id == workspace_id).all()
    for a in agents:
        a.status = "PAUSED"
    db.commit()
    record_audit(db, workspace_id, "boss", "AGENTS_PAUSED_ALL", actor_id=current_user.id)
    create_notification(db, workspace_id, "All agents paused", "All agents paused by Boss.", level="warning", category="agent")
    return {"message": "paused", "count": len(agents)}


@router.post("/resume-all")
def resume_all(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    agents = db.query(Agent).filter(Agent.workspace_id == workspace_id).all()
    for a in agents:
        # restore: manager active, others inactive (default). We'll set manager ACTIVE, others INACTIVE to preserve "not implemented" semantics
        if a.agent_key == "manager":
            a.status = "ACTIVE"
            a.health_status = "HEALTHY"
        else:
            a.status = "INACTIVE"
            a.health_status = "UNKNOWN"
    db.commit()
    record_audit(db, workspace_id, "boss", "AGENTS_RESUMED_ALL", actor_id=current_user.id)
    create_notification(db, workspace_id, "Agents resumed", "Agents resumed by Boss.", category="agent")
    return {"message": "resumed"}
