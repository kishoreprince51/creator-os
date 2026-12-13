from sqlalchemy import Column, String, Text, Integer, ForeignKey, JSON
from sqlalchemy.orm import relationship

from app.models.base import GUID, new_uuid, TimestampMixin, Base


class Project(Base, TimestampMixin):
    __tablename__ = "projects"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    owner_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    topic = Column(String(500), nullable=True)
    language = Column(String(32), default="en", nullable=False)
    target_audience = Column(String(255), nullable=True)
    platform_targets = Column(JSON, default=list, nullable=False)
    requested_duration_seconds = Column(Integer, nullable=True)
    budget_limit_cents = Column(Integer, nullable=True)
    status = Column(String(32), default="DRAFT", nullable=False, index=True)
    archived = Column(String(8), default="false", nullable=False)

    workspace = relationship("Workspace", back_populates="projects")
    tasks = relationship("Task", back_populates="project", cascade="all, delete-orphan")
    approvals = relationship("Approval", back_populates="project", cascade="all, delete-orphan")
    costs = relationship("CostRecord", back_populates="project")
