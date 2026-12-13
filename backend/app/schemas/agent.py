from typing import Optional, List, Dict, Any
from pydantic import BaseModel


class AgentOut(BaseModel):
    id: str
    workspace_id: str
    agent_key: str
    name: str
    description: Optional[str] = None
    version: str
    status: str
    health_status: str
    capabilities: List[str] = []
    permissions: List[str] = []
    current_task_id: Optional[str] = None
    last_execution_at: Optional[str] = None
    config: Dict[str, Any] = {}

    model_config = {"from_attributes": True}


class AgentDetail(AgentOut):
    runs_count: int = 0
