import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Text, JSON
from app.models.base import Base, GUID


class CreativeProject(Base):
    __tablename__ = "creative_projects"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(GUID(), ForeignKey("projects.id"), nullable=True)
    title = Column(String(300), nullable=False)
    topic = Column(Text, nullable=True)
    objective = Column(Text, nullable=True)
    audience = Column(String(300), nullable=True)
    language = Column(String(50), default="en")
    content_type = Column(String(100), nullable=True)
    tone = Column(String(100), nullable=True)
    target_duration = Column(Integer, nullable=True)
    aspect_ratio = Column(String(20), default="16:9")
    budget_limit = Column(Float, nullable=True)
    status = Column(String(50), default="DRAFT", index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CreativeBrief(Base):
    __tablename__ = "creative_briefs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    creative_project_id = Column(GUID(), ForeignKey("creative_projects.id"), nullable=False, index=True)
    brief_version = Column(Integer, default=1)
    brief_content = Column(JSON, nullable=True)
    research_report_ids = Column(JSON, nullable=True)
    approval_status = Column(String(50), default="PENDING")
    approved_by = Column(String(200), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Script(Base):
    __tablename__ = "scripts"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    creative_project_id = Column(GUID(), ForeignKey("creative_projects.id"), nullable=False, index=True)
    version = Column(Integer, default=1)
    title = Column(String(300), nullable=True)
    content = Column(JSON, nullable=True)
    language = Column(String(50), nullable=True)
    estimated_duration = Column(Integer, nullable=True)
    evidence_references = Column(JSON, nullable=True)
    status = Column(String(50), default="DRAFT")
    created_at = Column(DateTime, default=datetime.utcnow)


class Storyboard(Base):
    __tablename__ = "storyboards"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    creative_project_id = Column(GUID(), ForeignKey("creative_projects.id"), nullable=False, index=True)
    version = Column(Integer, default=1)
    title = Column(String(300), nullable=True)
    status = Column(String(50), default="DRAFT")
    created_at = Column(DateTime, default=datetime.utcnow)


class StoryboardScene(Base):
    __tablename__ = "storyboard_scenes"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    storyboard_id = Column(GUID(), ForeignKey("storyboards.id"), nullable=False, index=True)
    scene_number = Column(Integer, nullable=False)
    title = Column(String(300), nullable=True)
    narration = Column(Text, nullable=True)
    visual_description = Column(Text, nullable=True)
    camera_direction = Column(Text, nullable=True)
    lighting = Column(Text, nullable=True)
    duration = Column(Float, nullable=True)
    generation_prompt = Column(Text, nullable=True)
    negative_prompt = Column(Text, nullable=True)
    reference_assets = Column(JSON, nullable=True)
    status = Column(String(50), default="DRAFT")
    created_at = Column(DateTime, default=datetime.utcnow)


class CreativeProfile(Base):
    __tablename__ = "creative_profiles"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    profile_type = Column(String(50), nullable=False)
    profile_name = Column(String(200), nullable=False)
    profile_data = Column(JSON, nullable=True)
    consent_reference = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class GenerationProvider(Base):
    __tablename__ = "generation_providers"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    provider_name = Column(String(200), nullable=False)
    provider_type = Column(String(100), nullable=False)
    status = Column(String(50), default="NOT_CONFIGURED")
    capabilities = Column(JSON, nullable=True)
    documentation_url = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class GenerationModel(Base):
    __tablename__ = "generation_models"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    provider_id = Column(GUID(), ForeignKey("generation_providers.id"), nullable=False, index=True)
    model_name = Column(String(200), nullable=False)
    model_version = Column(String(200), nullable=True)
    capabilities = Column(JSON, nullable=True)
    resource_requirements = Column(JSON, nullable=True)
    pricing_metadata = Column(JSON, nullable=True)
    license_metadata = Column(JSON, nullable=True)
    availability_status = Column(String(50), default="NOT_CONFIGURED")
    last_verified_at = Column(DateTime, nullable=True)


class GenerationJob(Base):
    __tablename__ = "generation_jobs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    creative_project_id = Column(GUID(), ForeignKey("creative_projects.id"), nullable=False, index=True)
    scene_id = Column(GUID(), ForeignKey("storyboard_scenes.id"), nullable=True)
    provider_id = Column(GUID(), ForeignKey("generation_providers.id"), nullable=True)
    model_id = Column(GUID(), ForeignKey("generation_models.id"), nullable=True)
    provider_job_id = Column(String(200), nullable=True)
    job_type = Column(String(100), nullable=False)
    input_parameters = Column(JSON, nullable=True)
    estimated_cost = Column(Float, nullable=True)
    actual_cost = Column(Float, nullable=True)
    status = Column(String(50), default="QUEUED", index=True)
    error_details = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class GeneratedAsset(Base):
    __tablename__ = "generated_assets"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    creative_project_id = Column(GUID(), ForeignKey("creative_projects.id"), nullable=False, index=True)
    scene_id = Column(GUID(), ForeignKey("storyboard_scenes.id"), nullable=True)
    generation_job_id = Column(GUID(), ForeignKey("generation_jobs.id"), nullable=True)
    asset_type = Column(String(100), nullable=False)
    storage_key = Column(String(1024), nullable=True)
    checksum = Column(String(128), nullable=True)
    duration = Column(Float, nullable=True)
    metadata_json = Column(JSON, nullable=True)
    version = Column(Integer, default=1)
    approval_status = Column(String(50), default="PENDING")
    created_at = Column(DateTime, default=datetime.utcnow)


class VoiceProfile(Base):
    __tablename__ = "voice_profiles"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    provider_id = Column(GUID(), ForeignKey("generation_providers.id"), nullable=True)
    voice_id = Column(String(200), nullable=False)
    language = Column(String(50), nullable=True)
    voice_type = Column(String(50), nullable=True)
    authorization_status = Column(String(50), default="AUTHORIZED")
    consent_reference = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AudioGenerationJob(Base):
    __tablename__ = "audio_generation_jobs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    creative_project_id = Column(GUID(), ForeignKey("creative_projects.id"), nullable=False, index=True)
    scene_id = Column(GUID(), ForeignKey("storyboard_scenes.id"), nullable=True)
    audio_type = Column(String(50), nullable=False)  # voiceover/music/sfx
    provider_id = Column(GUID(), ForeignKey("generation_providers.id"), nullable=True)
    model_id = Column(GUID(), ForeignKey("generation_models.id"), nullable=True)
    input_parameters = Column(JSON, nullable=True)
    status = Column(String(50), default="QUEUED")
    output_asset_id = Column(GUID(), ForeignKey("generated_assets.id"), nullable=True)
    error_details = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)


class CreativeApproval(Base):
    __tablename__ = "creative_approvals"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    creative_project_id = Column(GUID(), ForeignKey("creative_projects.id"), nullable=False, index=True)
    object_type = Column(String(100), nullable=False)
    object_id = Column(String(200), nullable=False)
    requested_by = Column(String(200), nullable=True)
    approved_by = Column(String(200), nullable=True)
    status = Column(String(50), default="PENDING")
    comments = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)


class GenerationCostRecord(Base):
    __tablename__ = "generation_cost_records"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    generation_job_id = Column(GUID(), ForeignKey("generation_jobs.id"), nullable=True)
    provider = Column(String(200), nullable=True)
    currency = Column(String(10), default="USD")
    estimated_amount = Column(Float, nullable=True)
    actual_amount = Column(Float, nullable=True)
    billing_reference = Column(String(200), nullable=True)
    recorded_at = Column(DateTime, default=datetime.utcnow)
