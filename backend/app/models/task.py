from sqlalchemy import Column, String, Text, Integer, ForeignKey, JSON, DateTime, Table
from sqlalchemy.orm import relationship

from app.models.base import GUID, new_uuid, TimestampMixin, Base, utcnow


task_dependencies = Table(
    "task_dependencies",
    Base.metadata,
    Column("task_id", GUID(), ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True),
    Column("depends_on_task_id", GUID(), ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True),
)


class Task(Base, TimestampMixin):
    __tablename__ = "tasks"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = Column(GUID(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    parent_task_id = Column(GUID(), ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True, index=True)
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True)
    task_type = Column(String(64), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    input_payload = Column(JSON, default=dict, nullable=False)
    output_payload = Column(JSON, default=dict, nullable=False)
    status = Column(String(32), default="CREATED", nullable=False, index=True)
    priority = Column(Integer, default=5, nullable=False)
    idempotency_key = Column(String(255), nullable=True, index=True)
    retry_count = Column(Integer, default=0, nullable=False)
    max_retries = Column(Integer, default=3, nullable=False)
    progress = Column(Integer, default=0, nullable=False)
    heartbeat_at = Column(DateTime(timezone=True), nullable=True)
    scheduled_at = Column(DateTime(timezone=True), nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    error_code = Column(String(64), nullable=True)
    error_message = Column(Text, nullable=True)

    workspace = relationship("Workspace", back_populates="tasks")
    project = relationship("Project", back_populates="tasks")
    agent = relationship("Agent")
    parent = relationship("Task", remote_side="Task.id", backref="children")
    dependencies = relationship(
        "Task",
        secondary=task_dependencies,
        primaryjoin="Task.id==task_dependencies.c.task_id",
        secondaryjoin="Task.id==task_dependencies.c.depends_on_task_id",
        backref="dependents",
    )
    events = relationship("TaskEvent", back_populates="task", cascade="all, delete-orphan")
    agent_runs = relationship("AgentRun", back_populates="task")
    approvals = relationship("Approval", back_populates="task", cascade="all, delete-orphan")


class TaskEvent(Base, TimestampMixin):
    __tablename__ = "task_events"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    task_id = Column(GUID(), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = Column(String(64), nullable=False)
    actor_type = Column(String(32), nullable=False)  # boss/manager/agent/system
    actor_id = Column(String(128), nullable=True)
    message = Column(Text, nullable=True)
    payload = Column(JSON, default=dict, nullable=False)

    task = relationship("Task", back_populates="events")
