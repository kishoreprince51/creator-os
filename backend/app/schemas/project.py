from typing import Optional, List
from pydantic import BaseModel


class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None
    topic: Optional[str] = None
    language: str = "en"
    target_audience: Optional[str] = None
    platform_targets: List[str] = []
    requested_duration_seconds: Optional[int] = None
    budget_limit_cents: Optional[int] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    topic: Optional[str] = None
    language: Optional[str] = None
    target_audience: Optional[str] = None
    platform_targets: Optional[List[str]] = None
    requested_duration_seconds: Optional[int] = None
    budget_limit_cents: Optional[int] = None
    status: Optional[str] = None


class ProjectOut(BaseModel):
    id: str
    workspace_id: str
    name: str
    description: Optional[str] = None
    topic: Optional[str] = None
    language: str
    target_audience: Optional[str] = None
    platform_targets: List[str] = []
    requested_duration_seconds: Optional[int] = None
    budget_limit_cents: Optional[int] = None
    status: str
    created_at: str
    updated_at: str

    model_config = {"from_attributes": True}
