from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel


class TaskCreate(BaseModel):
    title: str
    description: Optional[str] = None
    task_type: str
    project_id: Optional[str] = None
    agent_id: Optional[str] = None
    priority: int = 5
    input_payload: Dict[str, Any] = {}
    idempotency_key: Optional[str] = None
    depends_on: List[str] = []
    max_retries: int = 3


class TaskOut(BaseModel):
    id: str
    workspace_id: str
    project_id: Optional[str] = None
    parent_task_id: Optional[str] = None
    agent_id: Optional[str] = None
    task_type: str
    title: str
    description: Optional[str] = None
    input_payload: Dict[str, Any] = {}
    output_payload: Dict[str, Any] = {}
    status: str
    priority: int
    idempotency_key: Optional[str] = None
    retry_count: int
    max_retries: int
    progress: int = 0
    heartbeat_at: Optional[datetime] = None
    scheduled_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TaskEventOut(BaseModel):
    id: str
    task_id: str
    event_type: str
    actor_type: str
    actor_id: Optional[str] = None
    message: Optional[str] = None
    payload: Dict[str, Any] = {}
    created_at: datetime

    model_config = {"from_attributes": True}
