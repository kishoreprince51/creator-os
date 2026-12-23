"""Persistent record for the unified video-production pipeline.

One row per pipeline execution. Stores structured artifacts with unique ids,
job id, timestamps, storage references, configuration and errors.
"""
from sqlalchemy import Column, String, Text, ForeignKey, JSON, DateTime
from app.models.base import Base, GUID, new_uuid, TimestampMixin


class ProductionPipelineRun(Base, TimestampMixin):
    __tablename__ = "production_pipeline_runs"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = Column(GUID(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    job_id = Column(String(64), nullable=False, index=True)
    status = Column(String(32), default="CREATED", nullable=False, index=True)
    input_path = Column(String(500), nullable=True)
    output_path = Column(String(500), nullable=True)
    config = Column(JSON, default=dict, nullable=False)
    artifacts = Column(JSON, default=list, nullable=False)
    qa_report = Column(JSON, default=dict, nullable=False)
    compliance = Column(JSON, default=dict, nullable=False)
    approval_id = Column(String(64), nullable=True)
    error = Column(Text, nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
