from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from app.database import get_db
from app.deps import get_current_user, get_workspace_id, require_boss
from app.agents.manager import plan_instruction

router = APIRouter(prefix="/manager", tags=["manager"])


class InstructionRequest(BaseModel):
    instruction: str
    project_id: Optional[str] = None


@router.post("/instructions")
def instruct(payload: InstructionRequest, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    parent, subtasks = plan_instruction(db, workspace_id, payload.instruction, payload.project_id, str(current_user.id))
    return {
        "parent_task_id": str(parent.id),
        "status": parent.status,
        "subtasks": [{"id": str(t.id), "task_type": t.task_type, "title": t.title, "status": t.status, "error_code": t.error_code} for t in subtasks],
    }
