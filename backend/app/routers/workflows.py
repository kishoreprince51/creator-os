from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import Optional

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.services import workflow as svc

router = APIRouter(prefix="/workflows", tags=["workflows"])


class WorkflowCreate(BaseModel):
    instruction: str = Field(min_length=3, max_length=4000)
    project_id: Optional[str] = None
    auto_start: bool = True


@router.get("/capabilities")
def capabilities():
    return svc.probe_capabilities()


@router.get("")
def list_workflows(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.list_workflows(db, workspace_id)


@router.post("")
def create_workflow(body: WorkflowCreate, db: Session = Depends(get_db),
                    workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    if not body.instruction.strip():
        raise HTTPException(400, "Instruction is required")
    if body.auto_start:
        wf_id = svc.start_workflow_async(db, workspace_id, body.instruction, body.project_id,
                                         str(current_user.id))
        wf = svc.get_workflow(db, workspace_id, wf_id)
    else:
        wf = svc.start_workflow(db, workspace_id, body.instruction, body.project_id,
                                str(current_user.id), auto_start=False)
    db.refresh(wf)
    return svc.workflow_dict(wf)


@router.get("/{workflow_id}")
def get_workflow(workflow_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    wf = svc.get_workflow(db, workspace_id, workflow_id)
    if not wf:
        raise HTTPException(404, "workflow not found")
    return svc.workflow_dict(wf)


@router.post("/{workflow_id}/cancel")
def cancel_workflow(workflow_id: str, db: Session = Depends(get_db),
                    workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    wf = svc.get_workflow(db, workspace_id, workflow_id)
    if not wf:
        raise HTTPException(404, "workflow not found")
    if wf.status in ("COMPLETED", "CANCELLED"):
        raise HTTPException(400, f"workflow is already {wf.status}")
    svc.cancel_workflow(db, wf)
    db.refresh(wf)
    return svc.workflow_dict(wf)


@router.post("/{workflow_id}/resume")
def resume_workflow(workflow_id: str, db: Session = Depends(get_db),
                    workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    wf = svc.get_workflow(db, workspace_id, workflow_id)
    if not wf:
        raise HTTPException(404, "workflow not found")
    if wf.status in ("COMPLETED",):
        raise HTTPException(400, "workflow is already complete")
    svc.resume_workflow(db, wf)
    db.refresh(wf)
    return svc.workflow_dict(wf)


@router.post("/{workflow_id}/stages/{stage_key}/retry")
def retry_stage(workflow_id: str, stage_key: str, db: Session = Depends(get_db),
                workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    wf = svc.get_workflow(db, workspace_id, workflow_id)
    if not wf:
        raise HTTPException(404, "workflow not found")
    ok, msg = svc.retry_stage(db, wf, stage_key)
    if not ok:
        raise HTTPException(400, msg)
    svc.resume_workflow(db, wf)
    db.refresh(wf)
    return svc.workflow_dict(wf)
