from sqlalchemy import Column, String, Text, Integer, ForeignKey, JSON, Boolean
from sqlalchemy.orm import relationship

from app.models.base import GUID, new_uuid, TimestampMixin, Base


class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=True)
    level = Column(String(32), default="info", nullable=False)
    category = Column(String(64), nullable=True)
    read = Column(Boolean, default=False, nullable=False)
    reference_type = Column(String(64), nullable=True)
    reference_id = Column(String(128), nullable=True)

    workspace = relationship("Workspace", back_populates="notifications")


class IntegrationConnection(Base, TimestampMixin):
    __tablename__ = "integration_connections"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    provider = Column(String(64), nullable=False)
    name = Column(String(255), nullable=False)
    status = Column(String(32), default="DISCONNECTED", nullable=False)
    secret_ref = Column(String(255), nullable=True)
    config = Column(JSON, default=dict, nullable=False)
    enabled = Column(Boolean, default=False, nullable=False)
    last_health_check = Column(String(64), nullable=True)

    workspace = relationship("Workspace", back_populates="integrations")


class BudgetPolicy(Base, TimestampMixin):
    __tablename__ = "budget_policies"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    monthly_limit_cents = Column(Integer, default=0, nullable=False)
    per_project_limit_cents = Column(Integer, nullable=True)
    approval_threshold_cents = Column(Integer, nullable=True)
    block_paid_operations = Column(Boolean, default=False, nullable=False)
    block_publishing = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    workspace = relationship("Workspace", back_populates="budgets")


class CostRecord(Base, TimestampMixin):
    __tablename__ = "cost_records"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = Column(GUID(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    task_id = Column(GUID(), ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True, index=True)
    category = Column(String(64), nullable=False)
    amount_cents = Column(Integer, default=0, nullable=False)
    currency = Column(String(8), default="USD", nullable=False)
    is_estimate = Column(Boolean, default=True, nullable=False)
    description = Column(Text, nullable=True)
    recorded_at = Column(String(64), nullable=True)

    workspace = relationship("Workspace", back_populates="costs")
    project = relationship("Project", back_populates="costs")


class AuditLog(Base, TimestampMixin):
    __tablename__ = "audit_logs"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_type = Column(String(32), nullable=False)
    actor_id = Column(String(128), nullable=True)
    action = Column(String(128), nullable=False, index=True)
    resource_type = Column(String(64), nullable=True)
    resource_id = Column(String(128), nullable=True)
    outcome = Column(String(32), default="SUCCESS", nullable=False)
    ip_address = Column(String(64), nullable=True)
    details = Column(JSON, default=dict, nullable=False)

    workspace = relationship("Workspace", back_populates="audit_logs")


class SystemSetting(Base, TimestampMixin):
    __tablename__ = "system_settings"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    key = Column(String(128), nullable=False, index=True)
    value = Column(JSON, default=dict, nullable=False)
    description = Column(Text, nullable=True)

    workspace = relationship("Workspace", back_populates="settings")
