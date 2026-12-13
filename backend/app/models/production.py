import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Text, JSON
from app.models.base import Base, GUID, new_uuid


class ProductionProject(Base):
    __tablename__ = "production_projects"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(String(200), nullable=True, index=True)
    script_id = Column(String(200), nullable=True)
    script_version = Column(Integer, nullable=True)
    storyboard_id = Column(String(200), nullable=True)
    storyboard_version = Column(Integer, nullable=True)
    production_profile = Column(String(100), nullable=True)
    status = Column(String(50), default="CREATED")
    budget = Column(Float, nullable=True)
    actual_cost = Column(Float, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)


class ProductionScene(Base):
    __tablename__ = "production_scenes"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    production_project_id = Column(GUID(), ForeignKey("production_projects.id"), nullable=False, index=True)
    storyboard_scene_id = Column(String(200), nullable=True)
    scene_number = Column(Integer, nullable=False)
    generation_specification = Column(JSON, nullable=True)
    duration_target = Column(Float, nullable=True)
    continuity_metadata = Column(JSON, nullable=True)
    status = Column(String(50), default="CREATED")


class GenerationSpec(Base):
    __tablename__ = "generation_specs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    scene_id = Column(GUID(), ForeignKey("production_scenes.id"), nullable=False, index=True)
    task_type = Column(String(50), nullable=False)
    prompt = Column(Text, nullable=True)
    negative_prompt = Column(Text, nullable=True)
    parameters = Column(JSON, nullable=True)
    required_capabilities = Column(JSON, nullable=True)
    selected_model_id = Column(GUID(), nullable=True)
    selected_provider_id = Column(GUID(), nullable=True)
    cost_estimate = Column(Float, nullable=True)
    approval_status = Column(String(50), default="PENDING")


class ProductionGenerationJob(Base):
    __tablename__ = "production_generation_jobs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    production_project_id = Column(GUID(), ForeignKey("production_projects.id"), nullable=False, index=True)
    scene_id = Column(GUID(), ForeignKey("production_scenes.id"), nullable=True, index=True)
    generation_spec_id = Column(GUID(), ForeignKey("generation_specs.id"), nullable=True)
    provider_id = Column(GUID(), nullable=True)
    model_id = Column(GUID(), nullable=True)
    provider_job_id = Column(String(200), nullable=True)
    idempotency_key = Column(String(200), nullable=True)
    job_type = Column(String(100), nullable=False)
    status = Column(String(50), default="CREATED", index=True)
    estimated_cost = Column(Float, nullable=True)
    actual_cost = Column(Float, nullable=True)
    failure_reason = Column(Text, nullable=True)
    submitted_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class GenerationJobEvent(Base):
    __tablename__ = "generation_job_events"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    job_id = Column(GUID(), ForeignKey("production_generation_jobs.id"), nullable=False, index=True)
    previous_status = Column(String(50), nullable=True)
    new_status = Column(String(50), nullable=False)
    event_type = Column(String(100), nullable=True)
    event_metadata = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ProductionAsset(Base):
    __tablename__ = "production_assets"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    production_project_id = Column(GUID(), ForeignKey("production_projects.id"), nullable=False, index=True)
    scene_id = Column(GUID(), ForeignKey("production_scenes.id"), nullable=True, index=True)
    asset_id = Column(String(200), nullable=True)
    asset_type = Column(String(50), nullable=False)
    asset_version = Column(Integer, default=1)
    storage_reference = Column(String(1024), nullable=True)
    checksum = Column(String(128), nullable=True)
    duration = Column(Float, nullable=True)
    resolution = Column(String(50), nullable=True)
    format = Column(String(50), nullable=True)
    status = Column(String(50), default="PENDING")
    created_at = Column(DateTime, default=datetime.utcnow)


class CharacterProfile(Base):
    __tablename__ = "character_profiles"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    production_project_id = Column(GUID(), ForeignKey("production_projects.id"), nullable=False, index=True)
    character_name = Column(String(200), nullable=False)
    visual_description = Column(Text, nullable=True)
    reference_assets = Column(JSON, nullable=True)
    consent_reference = Column(String(200), nullable=True)
    voice_profile_id = Column(String(200), nullable=True)
    consistency_settings = Column(JSON, nullable=True)


class ContinuityAssessment(Base):
    __tablename__ = "continuity_assessments"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    scene_id = Column(GUID(), ForeignKey("production_scenes.id"), nullable=False, index=True)
    compared_scene_ids = Column(JSON, nullable=True)
    assessment_metrics = Column(JSON, nullable=True)
    findings = Column(JSON, nullable=True)
    review_status = Column(String(50), default="PENDING")


class AudioProductionAsset(Base):
    __tablename__ = "audio_production_assets"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    production_project_id = Column(GUID(), ForeignKey("production_projects.id"), nullable=False, index=True)
    scene_id = Column(GUID(), ForeignKey("production_scenes.id"), nullable=True)
    audio_category = Column(String(50), nullable=False)
    provider_id = Column(String(200), nullable=True)
    model_id = Column(String(200), nullable=True)
    asset_id = Column(String(200), nullable=True)
    timing_metadata = Column(JSON, nullable=True)
    rights_status = Column(String(50), default="UNKNOWN")
    approval_status = Column(String(50), default="PENDING")


class GenerationApproval(Base):
    __tablename__ = "generation_approvals"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    generation_job_id = Column(GUID(), ForeignKey("production_generation_jobs.id"), nullable=True)
    production_asset_id = Column(GUID(), ForeignKey("production_assets.id"), nullable=True)
    requested_by = Column(String(200), nullable=True)
    approved_by = Column(String(200), nullable=True)
    decision = Column(String(50), nullable=False)
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ProductionHandoverRecord(Base):
    __tablename__ = "production_handover_records"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    production_project_id = Column(GUID(), ForeignKey("production_projects.id"), nullable=False, index=True)
    editing_project_id = Column(String(200), nullable=True)
    handover_version = Column(Integer, default=1)
    asset_manifest = Column(JSON, nullable=True)
    validation_status = Column(String(50), default="PENDING")
    created_at = Column(DateTime, default=datetime.utcnow)
