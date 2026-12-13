from sqlalchemy import Column, String, Text, Integer, ForeignKey, JSON, Boolean
from sqlalchemy.orm import relationship

from app.models.base import GUID, new_uuid, TimestampMixin, Base


class Agent(Base, TimestampMixin):
    __tablename__ = "agents"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_key = Column(String(64), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    version = Column(String(32), default="1.0.0", nullable=False)
    status = Column(String(32), default="INACTIVE", nullable=False)  # ACTIVE/INACTIVE/PAUSED
    health_status = Column(String(32), default="UNKNOWN", nullable=False)
    config = Column(JSON, default=dict, nullable=False)
    current_task_id = Column(GUID(), nullable=True)
    last_execution_at = Column(String(64), nullable=True)
    is_system = Column(Boolean, default=True, nullable=False)

    workspace = relationship("Workspace", back_populates="agents")
    capabilities = relationship("AgentCapability", back_populates="agent", cascade="all, delete-orphan")
    permissions = relationship("AgentPermission", back_populates="agent", cascade="all, delete-orphan")
    runs = relationship("AgentRun", back_populates="agent", cascade="all, delete-orphan")


class AgentCapability(Base, TimestampMixin):
    __tablename__ = "agent_capabilities"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    capability = Column(String(128), nullable=False)

    agent = relationship("Agent", back_populates="capabilities")


class AgentPermission(Base, TimestampMixin):
    __tablename__ = "agent_permissions"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    permission = Column(String(128), nullable=False)
    granted = Column(Boolean, default=True, nullable=False)

    agent = relationship("Agent", back_populates="permissions")


class AgentRun(Base, TimestampMixin):
    __tablename__ = "agent_runs"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id = Column(GUID(), ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True, index=True)
    status = Column(String(32), default="RUNNING", nullable=False)
    input_payload = Column(JSON, default=dict, nullable=False)
    output_payload = Column(JSON, default=dict, nullable=False)
    error_message = Column(Text, nullable=True)
    started_at = Column(String(64), nullable=True)
    completed_at = Column(String(64), nullable=True)
    run_id = Column(String(64), nullable=False, unique=True, index=True)

    agent = relationship("Agent", back_populates="runs")
    task = relationship("Task", back_populates="agent_runs")
