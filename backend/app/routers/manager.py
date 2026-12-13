from fastapi import APIRouter, Depends, HTTPException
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


class MediaAnalysisRequest(BaseModel):
    asset_id: str
    operations: Optional[list] = None
    options: Optional[dict] = None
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


@router.post("/media/analyze")
def manager_media_analyze(payload: MediaAnalysisRequest, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    from app.models import Task, Agent, MediaAsset
    from app.models.base import new_uuid
    from app.services.media_service import run_full_pipeline
    agent = db.query(Agent).filter(Agent.workspace_id == workspace_id, Agent.agent_key == "video_analysis").first()
    asset = db.query(MediaAsset).filter(MediaAsset.id == payload.asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="asset not found")
    task = Task(
        id=new_uuid(), workspace_id=workspace_id, project_id=payload.project_id or asset.project_id,
        agent_id=agent.id if agent else None, task_type="VIDEO_ANALYSIS",
        title=f"Analyze media: {asset.original_filename}", description="media analysis",
        input_payload={"asset_id": payload.asset_id, "operations": payload.operations},
        status="RUNNING", priority=5,
    )
    db.add(task); db.commit(); db.refresh(task)
    ops = payload.operations or ["metadata", "audio_extraction", "transcription", "frame_extraction", "scene_detection", "video_analysis", "audio_analysis"]
    result = run_full_pipeline(asset, db, ops, payload.options or {})
    task.status = "SUCCEEDED" if not result["errors"] else "PARTIAL"
    from datetime import datetime, timezone
    task.completed_at = datetime.now(timezone.utc)
    task.output_payload = result
    db.commit()
    return {"task_id": str(task.id), "asset_id": payload.asset_id, "status": result["status"], "results": result["results"], "errors": result["errors"]}
