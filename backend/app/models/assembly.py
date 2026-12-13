import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Text, JSON
from app.models.base import Base, GUID, new_uuid


class TimelineAssemblyJob(Base):
    __tablename__ = "timeline_assembly_jobs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(String(200), nullable=True)
    script_id = Column(String(200), nullable=True)
    storyboard_id = Column(String(200), nullable=True)
    production_project_id = Column(GUID(), ForeignKey("production_projects.id"), nullable=True)
    timeline_id = Column(GUID(), ForeignKey("timelines.id"), nullable=True)
    editing_project_id = Column(GUID(), ForeignKey("editing_projects.id"), nullable=True)
    source_version = Column(Integer, nullable=True)
    status = Column(String(50), default="CREATED")
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)


class TimelineAssetMapping(Base):
    __tablename__ = "timeline_asset_mappings"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    assembly_job_id = Column(GUID(), ForeignKey("timeline_assembly_jobs.id"), nullable=False, index=True)
    scene_id = Column(GUID(), nullable=True)
    asset_id = Column(String(200), nullable=True)
    asset_version = Column(Integer, nullable=True)
    target_track_id = Column(String(200), nullable=True)
    mapping_type = Column(String(50), nullable=False)
    validation_status = Column(String(50), default="PENDING")


class TimelineSyncReport(Base):
    __tablename__ = "timeline_sync_reports"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    timeline_id = Column(GUID(), ForeignKey("timelines.id"), nullable=False, index=True)
    sync_type = Column(String(50), nullable=False)
    expected_duration = Column(Float, nullable=True)
    actual_duration = Column(Float, nullable=True)
    drift = Column(Float, nullable=True)
    findings = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AudioMixProfile(Base):
    __tablename__ = "audio_mix_profiles"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(String(200), nullable=True)
    profile_name = Column(String(200), nullable=False)
    normalization_settings = Column(JSON, nullable=True)
    ducking_settings = Column(JSON, nullable=True)
    gain_settings = Column(JSON, nullable=True)
    compression_settings = Column(JSON, nullable=True)
    version = Column(Integer, default=1)


class PlatformExportProfile(Base):
    __tablename__ = "platform_export_profiles"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    profile_name = Column(String(200), nullable=False)
    destination_platform = Column(String(100), nullable=True)
    aspect_ratio = Column(String(20), nullable=True)
    resolution = Column(String(50), nullable=True)
    frame_rate = Column(Integer, nullable=True)
    video_codec = Column(String(50), default="libx264")
    audio_codec = Column(String(50), default="aac")
    bitrate_settings = Column(JSON, nullable=True)
    verification_status = Column(String(50), default="UNVERIFIED")
    verified_at = Column(DateTime, nullable=True)


class RenderPlan(Base):
    __tablename__ = "render_plans"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    timeline_id = Column(GUID(), ForeignKey("timelines.id"), nullable=False, index=True)
    timeline_version = Column(Integer, nullable=True)
    export_profile_id = Column(GUID(), ForeignKey("platform_export_profiles.id"), nullable=True)
    render_configuration = Column(JSON, nullable=True)
    input_manifest = Column(JSON, nullable=True)
    configuration_checksum = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ProductionRenderJob(Base):
    __tablename__ = "production_render_jobs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    render_plan_id = Column(GUID(), ForeignKey("render_plans.id"), nullable=True)
    status = Column(String(50), default="CREATED", index=True)
    worker_id = Column(String(200), nullable=True)
    ffmpeg_version = Column(String(200), nullable=True)
    encoder = Column(String(50), nullable=True)
    output_path = Column(String(1024), nullable=True)
    output_checksum = Column(String(128), nullable=True)
    output_metadata = Column(JSON, nullable=True)
    error_details = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class RenderJobEvent(Base):
    __tablename__ = "production_render_job_events"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    render_job_id = Column(GUID(), ForeignKey("production_render_jobs.id"), nullable=False, index=True)
    event_type = Column(String(100), nullable=False)
    previous_status = Column(String(50), nullable=True)
    new_status = Column(String(50), nullable=False)
    event_data = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ProductionRenderQAReport(Base):
    __tablename__ = "production_render_qa_reports"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    render_job_id = Column(GUID(), ForeignKey("production_render_jobs.id"), nullable=False, index=True)
    output_checksum = Column(String(128), nullable=True)
    technical_results = Column(JSON, nullable=True)
    audio_results = Column(JSON, nullable=True)
    visual_results = Column(JSON, nullable=True)
    subtitle_results = Column(JSON, nullable=True)
    content_results = Column(JSON, nullable=True)
    final_status = Column(String(50), default="NOT_RUN")
    created_at = Column(DateTime, default=datetime.utcnow)


class ExportVariant(Base):
    __tablename__ = "export_variants"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(String(200), nullable=True)
    source_timeline_id = Column(GUID(), ForeignKey("timelines.id"), nullable=True)
    render_job_id = Column(GUID(), ForeignKey("production_render_jobs.id"), nullable=True)
    destination_platform = Column(String(100), nullable=True)
    aspect_ratio = Column(String(20), nullable=True)
    resolution = Column(String(50), nullable=True)
    output_asset_id = Column(String(200), nullable=True)
    qa_status = Column(String(50), default="NOT_RUN")
    approval_status = Column(String(50), default="PENDING")
    created_at = Column(DateTime, default=datetime.utcnow)


class DeliveryPackage(Base):
    __tablename__ = "delivery_packages"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(String(200), nullable=True)
    package_version = Column(Integer, default=1)
    output_manifest = Column(JSON, nullable=True)
    content_passport_id = Column(String(200), nullable=True)
    validation_status = Column(String(50), default="PENDING")
    created_at = Column(DateTime, default=datetime.utcnow)


class DeliveryPackageAsset(Base):
    __tablename__ = "delivery_package_assets"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    package_id = Column(GUID(), ForeignKey("delivery_packages.id"), nullable=False, index=True)
    asset_id = Column(String(200), nullable=True)
    role = Column(String(100), nullable=True)
    checksum = Column(String(128), nullable=True)
    storage_reference = Column(String(1024), nullable=True)
