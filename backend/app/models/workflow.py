from sqlalchemy import Column, String, Text, Integer, ForeignKey, JSON, DateTime
from sqlalchemy.orm import relationship

from app.models.base import Base, GUID, new_uuid, utcnow


class WorkflowRun(Base):
    """One Boss command, from planning to completion. Persists every stage."""
    __tablename__ = "workflow_runs"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = Column(GUID(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    creative_project_id = Column(GUID(), ForeignKey("creative_projects.id", ondelete="SET NULL"), nullable=True)
    parent_task_id = Column(GUID(), ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True)
    instruction = Column(Text, nullable=False)
    title = Column(String(300), nullable=False)
    topic = Column(Text, nullable=True)
    content_type = Column(String(64), nullable=True)
    language = Column(String(32), default="en", nullable=False)
    platforms = Column(JSON, default=list, nullable=False)
    target_duration = Column(Integer, nullable=True)
    plan_source = Column(String(32), default="RULES", nullable=False)
    status = Column(String(40), default="PLANNING", nullable=False, index=True)
    current_stage = Column(String(64), nullable=True)
    blockers = Column(JSON, default=list, nullable=False)
    requested_by = Column(String(128), nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    stages = relationship("WorkflowStage", back_populates="workflow", cascade="all, delete-orphan",
                          order_by="WorkflowStage.position")


class WorkflowStage(Base):
    __tablename__ = "workflow_stages"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workflow_id = Column(GUID(), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id = Column(GUID(), ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True)
    position = Column(Integer, default=0, nullable=False)
    stage_key = Column(String(64), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    agent_key = Column(String(64), nullable=True)
    status = Column(String(32), default="PENDING", nullable=False)
    progress = Column(Integer, default=0, nullable=False)
    output = Column(JSON, default=dict, nullable=False)
    error_code = Column(String(64), nullable=True)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    workflow = relationship("WorkflowRun", back_populates="stages")
