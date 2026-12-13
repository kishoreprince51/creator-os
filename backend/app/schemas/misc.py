from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel


class ApprovalOut(BaseModel):
    id: str
    workspace_id: str
    project_id: Optional[str] = None
    task_id: Optional[str] = None
    approval_type: str
    status: str
    requested_by: Optional[str] = None
    decided_by: Optional[str] = None
    decided_at: Optional[str] = None
    reason: Optional[str] = None
    payload: Dict[str, Any] = {}
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class NotificationOut(BaseModel):
    id: str
    workspace_id: str
    title: str
    message: Optional[str] = None
    level: str
    category: Optional[str] = None
    read: bool
    reference_type: Optional[str] = None
    reference_id: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditLogOut(BaseModel):
    id: str
    workspace_id: str
    actor_type: str
    actor_id: Optional[str] = None
    action: str
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    outcome: str
    details: Dict[str, Any] = {}
    created_at: datetime

    model_config = {"from_attributes": True}


class IntegrationOut(BaseModel):
    id: str
    workspace_id: str
    provider: str
    name: str
    status: str
    enabled: bool
    config: Dict[str, Any] = {}
    created_at: datetime

    model_config = {"from_attributes": True}


class BudgetPolicyOut(BaseModel):
    id: str
    workspace_id: str
    name: str
    monthly_limit_cents: int
    per_project_limit_cents: Optional[int] = None
    approval_threshold_cents: Optional[int] = None
    block_paid_operations: bool
    block_publishing: bool
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class CostRecordOut(BaseModel):
    id: str
    workspace_id: str
    project_id: Optional[str] = None
    task_id: Optional[str] = None
    category: str
    amount_cents: int
    currency: str
    is_estimate: bool
    description: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class SystemSettingOut(BaseModel):
    id: str
    workspace_id: str
    key: str
    value: Dict[str, Any] = {}
    description: Optional[str] = None

    model_config = {"from_attributes": True}
