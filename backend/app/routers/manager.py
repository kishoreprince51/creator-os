from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from app.database import get_db
from app.deps import get_current_user, get_workspace_id, require_boss
from app.agents.manager import plan_instruction
from app.services.researcher import run_research

router = APIRouter(prefix="/manager", tags=["manager"])


class InstructionRequest(BaseModel):
    instruction: str
    project_id: Optional[str] = None


class ResearchRequest(BaseModel):
    topic: str
    days: int = 30
    research_type: str = "github_research"
    project_id: Optional[str] = None


@router.post("/instructions")
def instruct(payload: InstructionRequest, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    parent, subtasks = plan_instruction(db, workspace_id, payload.instruction, payload.project_id, str(current_user.id))
    return {
        "parent_task_id": str(parent.id),
        "status": parent.status,
        "subtasks": [{"id": str(t.id), "task_type": t.task_type, "title": t.title, "status": t.status, "error_code": t.error_code} for t in subtasks],
    }


@router.post("/research")
def manager_research(payload: ResearchRequest, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    # create a task assigned to researcher
    from app.models import Task, Agent
    from app.models.base import new_uuid
    agent = db.query(Agent).filter(Agent.workspace_id == workspace_id, Agent.agent_key == "researcher").first()
    task = Task(
        id=new_uuid(), workspace_id=workspace_id, project_id=payload.project_id,
        agent_id=agent.id if agent else None, task_type="RESEARCH",
        title=f"Research: {payload.topic}", description=payload.topic,
        input_payload={"topic": payload.topic, "days": payload.days},
        status="RUNNING", priority=5,
    )
    db.add(task); db.commit(); db.refresh(task)
    run = run_research(db, workspace_id, payload.research_type, payload.topic, days=payload.days, initiated_by=str(current_user.id), project_id=payload.project_id)
    task.status = "SUCCEEDED"
    from datetime import datetime, timezone
    task.completed_at = datetime.now(timezone.utc)
    task.output_payload = {"run_id": str(run.id)}
    db.commit()
    return {"task_id": str(task.id), "run_id": str(run.id), "status": run.status, "summary": run.summary}
