from sqlalchemy import Column, String, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship

from app.models.base import GUID, new_uuid, TimestampMixin, Base


class Approval(Base, TimestampMixin):
    __tablename__ = "approvals"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = Column(GUID(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    task_id = Column(GUID(), ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True, index=True)
    approval_type = Column(String(64), nullable=False)
    status = Column(String(32), default="PENDING", nullable=False, index=True)  # PENDING/APPROVED/REJECTED
    requested_by = Column(String(128), nullable=True)
    decided_by = Column(String(128), nullable=True)
    decided_at = Column(String(64), nullable=True)
    reason = Column(Text, nullable=True)
    payload = Column(JSON, default=dict, nullable=False)

    workspace = relationship("Workspace", back_populates="approvals")
    project = relationship("Project", back_populates="approvals")
    task = relationship("Task", back_populates="approvals")
