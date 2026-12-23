"""Persistent video production engine jobs (text-to-video, image-to-video, faceless)."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, Integer, Float, Boolean, DateTime, ForeignKey, JSON
from app.models.base import Base, GUID


class VideoJob(Base):
    __tablename__ = "video_jobs"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(120), nullable=True)
    project_id = Column(String(120), nullable=True, index=True)
    workflow_type = Column(String(40), nullable=False, index=True)  # text_to_video | image_to_video | faceless
    provider = Column(String(80), nullable=False)
    prompt = Column(Text, nullable=True)
    input_assets = Column(JSON, default=list)       # [{"role": "image"|"voiceover"|"music", "asset_id": "..."}]
    parameters = Column(JSON, default=dict)
    status = Column(String(20), default="QUEUED", nullable=False, index=True)  # QUEUED|RUNNING|SUCCEEDED|FAILED|CANCELLED
    progress = Column(Integer, default=0)
    stage = Column(String(80), default="queued")
    error = Column(Text, nullable=True)
    error_code = Column(String(80), nullable=True)
    scene_plan = Column(JSON, default=list)
    scene_outputs = Column(JSON, default=list)
    output_path = Column(String(500), nullable=True)
    thumbnail_path = Column(String(500), nullable=True)
    output_checksum = Column(String(128), nullable=True)
    qa_report = Column(JSON, default=dict)
    approval_id = Column(String(64), nullable=True)
    approval_status = Column(String(30), nullable=True)  # PENDING | APPROVED | REJECTED | REVISION_REQUESTED
    publish_approval_id = Column(String(64), nullable=True)
    publish_approved = Column(Boolean, default=False)
    cost_estimate = Column(Float, nullable=True)
    cost_actual = Column(Float, nullable=True)
    currency = Column(String(10), default="USD")
    cost_approved = Column(Boolean, default=False)
    cancel_requested = Column(Boolean, default=False)
    attempt = Column(Integer, default=1)
    logs = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow)
