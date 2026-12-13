import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import relationship

from app.models.base import Base, GUID


class MediaAsset(Base):
    __tablename__ = "media_assets"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(GUID(), ForeignKey("projects.id"), nullable=True, index=True)
    uploaded_by = Column(GUID(), ForeignKey("users.id"), nullable=True)
    original_filename = Column(String(512), nullable=False)
    internal_storage_key = Column(String(1024), nullable=False)
    media_type = Column(String(50), nullable=False)  # video/audio/image
    mime_type = Column(String(200), nullable=True)
    file_size = Column(Integer, nullable=False)
    checksum = Column(String(128), nullable=True)
    duration = Column(Float, nullable=True)
    status = Column(String(50), default="UPLOADED", nullable=False, index=True)
    permission_status = Column(String(50), default="USER_OWNED", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    streams = relationship("MediaStream", back_populates="asset", cascade="all, delete-orphan")
    processing_runs = relationship("MediaProcessingRun", back_populates="asset", cascade="all, delete-orphan")
    derivatives = relationship("MediaDerivative", back_populates="source_asset", cascade="all, delete-orphan")
    transcripts = relationship("Transcript", back_populates="asset", cascade="all, delete-orphan")
    frames = relationship("MediaFrame", back_populates="asset", cascade="all, delete-orphan")
    scenes = relationship("MediaScene", back_populates="asset", cascade="all, delete-orphan")
    analyses = relationship("MediaAnalysis", back_populates="asset", cascade="all, delete-orphan")
    rights = relationship("MediaRights", back_populates="asset", uselist=False, cascade="all, delete-orphan")


class MediaStream(Base):
    __tablename__ = "media_streams"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(GUID(), ForeignKey("media_assets.id"), nullable=False, index=True)
    stream_index = Column(Integer, nullable=False)
    stream_type = Column(String(50), nullable=False)
    codec = Column(String(100), nullable=True)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    frame_rate = Column(Float, nullable=True)
    sample_rate = Column(Integer, nullable=True)
    channels = Column(Integer, nullable=True)
    bitrate = Column(Integer, nullable=True)
    metadata_json = Column(JSON, nullable=True)

    asset = relationship("MediaAsset", back_populates="streams")


class MediaProcessingRun(Base):
    __tablename__ = "media_processing_runs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(GUID(), ForeignKey("media_assets.id"), nullable=False, index=True)
    task_id = Column(GUID(), ForeignKey("tasks.id"), nullable=True)
    processing_type = Column(String(100), nullable=False)
    status = Column(String(50), default="PENDING", nullable=False, index=True)
    worker_id = Column(String(100), nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    error_details = Column(Text, nullable=True)
    parameters = Column(JSON, nullable=True)
    software_versions = Column(JSON, nullable=True)

    asset = relationship("MediaAsset", back_populates="processing_runs")


class MediaDerivative(Base):
    __tablename__ = "media_derivatives"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    source_asset_id = Column(GUID(), ForeignKey("media_assets.id"), nullable=False, index=True)
    derivative_type = Column(String(100), nullable=False)
    storage_key = Column(String(1024), nullable=False)
    file_size = Column(Integer, nullable=True)
    checksum = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    source_asset = relationship("MediaAsset", back_populates="derivatives")


class Transcript(Base):
    __tablename__ = "transcripts"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(GUID(), ForeignKey("media_assets.id"), nullable=False, index=True)
    model_name = Column(String(200), nullable=False)
    model_version = Column(String(200), nullable=True)
    language = Column(String(50), nullable=True)
    full_text = Column(Text, nullable=True)
    transcript_version = Column(Integer, default=1, nullable=False)
    status = Column(String(50), default="COMPLETED", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    asset = relationship("MediaAsset", back_populates="transcripts")
    segments = relationship("TranscriptSegment", back_populates="transcript", cascade="all, delete-orphan")


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    transcript_id = Column(GUID(), ForeignKey("transcripts.id"), nullable=False, index=True)
    segment_index = Column(Integer, nullable=False)
    start_time = Column(Float, nullable=False)
    end_time = Column(Float, nullable=False)
    text = Column(Text, nullable=False)
    speaker_id = Column(String(100), nullable=True)
    confidence = Column(Float, nullable=True)

    transcript = relationship("Transcript", back_populates="segments")


class MediaFrame(Base):
    __tablename__ = "media_frames"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(GUID(), ForeignKey("media_assets.id"), nullable=False, index=True)
    timestamp = Column(Float, nullable=False)
    storage_key = Column(String(1024), nullable=False)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    extraction_method = Column(String(100), nullable=True)
    processing_run_id = Column(GUID(), ForeignKey("media_processing_runs.id"), nullable=True)

    asset = relationship("MediaAsset", back_populates="frames")


class MediaScene(Base):
    __tablename__ = "media_scenes"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(GUID(), ForeignKey("media_assets.id"), nullable=False, index=True)
    start_time = Column(Float, nullable=False)
    end_time = Column(Float, nullable=False)
    representative_frame_id = Column(GUID(), ForeignKey("media_frames.id"), nullable=True)
    description = Column(Text, nullable=True)
    detection_method = Column(String(100), nullable=True)
    confidence = Column(Float, nullable=True)

    asset = relationship("MediaAsset", back_populates="scenes")


class MediaAnalysis(Base):
    __tablename__ = "media_analysis"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(GUID(), ForeignKey("media_assets.id"), nullable=False, index=True)
    analysis_type = Column(String(100), nullable=False)
    model_name = Column(String(200), nullable=True)
    model_version = Column(String(200), nullable=True)
    structured_result = Column(JSON, nullable=True)
    evidence_references = Column(JSON, nullable=True)
    confidence = Column(Float, nullable=True)
    limitations = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    asset = relationship("MediaAsset", back_populates="analyses")


class MediaRights(Base):
    __tablename__ = "media_rights"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(GUID(), ForeignKey("media_assets.id"), nullable=False, unique=True, index=True)
    owner = Column(String(200), nullable=True)
    source_type = Column(String(100), nullable=True)
    source_url = Column(Text, nullable=True)
    permission_status = Column(String(50), default="USER_OWNED", nullable=False)
    license_reference = Column(String(500), nullable=True)
    commercial_permission = Column(String(50), default="unknown", nullable=False)
    modification_permission = Column(String(50), default="unknown", nullable=False)
    distribution_permission = Column(String(50), default="unknown", nullable=False)
    consent_status = Column(String(50), default="not_required", nullable=False)
    attribution_requirements = Column(Text, nullable=True)
    reviewer = Column(String(200), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)

    asset = relationship("MediaAsset", back_populates="rights")


class MediaCollection(Base):
    __tablename__ = "media_collections"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(GUID(), ForeignKey("projects.id"), nullable=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
