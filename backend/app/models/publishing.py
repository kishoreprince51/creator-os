import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Text, JSON
from app.models.base import Base, GUID, new_uuid


class PlatformAccount(Base):
    __tablename__ = "platform_accounts"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    platform = Column(String(100), nullable=False, index=True)
    platform_account_id = Column(String(300), nullable=False, index=True)
    display_name = Column(String(300), nullable=True)
    account_type = Column(String(100), nullable=True)
    connection_status = Column(String(50), default="CONNECTED")
    granted_scopes = Column(JSON, nullable=True)
    token_expires_at = Column(DateTime, nullable=True)
    capability_status = Column(String(50), default="NOT_CONFIGURED")
    last_checked_at = Column(DateTime, nullable=True)
    last_error = Column(Text, nullable=True)
    connected_by = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)


class EncryptedPlatformCredential(Base):
    __tablename__ = "encrypted_platform_credentials"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    account_id = Column(GUID(), ForeignKey("platform_accounts.id"), nullable=False, index=True)
    access_token_ciphertext = Column(Text, nullable=False)
    refresh_token_ciphertext = Column(Text, nullable=True)
    token_type = Column(String(50), default="Bearer")
    expires_at = Column(DateTime, nullable=True)
    rotated_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class OAuthAuthorizationSession(Base):
    __tablename__ = "oauth_authorization_sessions"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    platform = Column(String(100), nullable=False)
    state = Column(String(200), nullable=False, unique=True, index=True)
    code_verifier = Column(String(300), nullable=True)
    redirect_uri = Column(String(500), nullable=False)
    status = Column(String(50), default="PENDING")
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=True)


class PublishingCampaign(Base):
    __tablename__ = "publishing_campaigns"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(String(200), nullable=True)
    asset_id = Column(String(200), nullable=False)
    asset_version = Column(Integer, default=1)
    checksum = Column(String(128), nullable=False)
    storage_reference = Column(String(1024), nullable=True)
    clearance_id = Column(String(200), nullable=True)
    name = Column(String(300), nullable=True)
    status = Column(String(50), default="DRAFT")
    created_by = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)


class PublishingCampaignDestination(Base):
    __tablename__ = "publishing_campaign_destinations"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    campaign_id = Column(GUID(), ForeignKey("publishing_campaigns.id"), nullable=False, index=True)
    account_id = Column(GUID(), ForeignKey("platform_accounts.id"), nullable=False)
    platform = Column(String(100), nullable=False)
    mode = Column(String(50), default="PUBLISH_NOW")
    scheduled_for = Column(DateTime, nullable=True)
    timezone = Column(String(100), default="UTC")
    metadata_snapshot = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class PublishingJob(Base):
    __tablename__ = "publishing_jobs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    campaign_id = Column(GUID(), ForeignKey("publishing_campaigns.id"), nullable=False, index=True)
    destination_id = Column(GUID(), ForeignKey("publishing_campaign_destinations.id"), nullable=False)
    platform = Column(String(100), nullable=False)
    account_id = Column(GUID(), ForeignKey("platform_accounts.id"), nullable=False)
    asset_id = Column(String(200), nullable=False)
    asset_version = Column(Integer, default=1)
    checksum = Column(String(128), nullable=False)
    storage_reference = Column(String(1024), nullable=True)
    clearance_id = Column(String(200), nullable=True)
    authorization_id = Column(String(200), nullable=True)
    idempotency_key = Column(String(300), nullable=False, unique=True, index=True)
    state = Column(String(50), default="CREATED", index=True)
    mode = Column(String(50), default="PUBLISH_NOW")
    upload_id = Column(String(300), nullable=True)
    platform_job_id = Column(String(300), nullable=True)
    publication_id = Column(String(300), nullable=True)
    publication_url = Column(String(1024), nullable=True)
    platform_state = Column(String(100), nullable=True)
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    next_retry_at = Column(DateTime, nullable=True)
    error_code = Column(String(100), nullable=True)
    error_details = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)


class PublishingJobEvent(Base):
    __tablename__ = "publishing_job_events"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    job_id = Column(GUID(), ForeignKey("publishing_jobs.id"), nullable=False, index=True)
    previous_state = Column(String(50), nullable=True)
    new_state = Column(String(50), nullable=False)
    event_type = Column(String(100), nullable=True)
    detail = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class PublishingUploadSession(Base):
    __tablename__ = "publishing_upload_sessions"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    job_id = Column(GUID(), ForeignKey("publishing_jobs.id"), nullable=False, index=True)
    platform = Column(String(100), nullable=False)
    upload_url = Column(Text, nullable=True)
    bytes_sent = Column(Integer, default=0)
    total_bytes = Column(Integer, default=0)
    resumable = Column(String(10), default="false")
    state = Column(String(50), default="OPEN")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)


class PublishingMetadataSnapshot(Base):
    __tablename__ = "publishing_metadata_snapshots"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    job_id = Column(GUID(), ForeignKey("publishing_jobs.id"), nullable=True, index=True)
    campaign_destination_id = Column(GUID(), ForeignKey("publishing_campaign_destinations.id"), nullable=True)
    platform = Column(String(100), nullable=True)
    metadata_json = Column(JSON, nullable=True)
    metadata_checksum = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class PublishingSchedule(Base):
    __tablename__ = "publishing_schedules"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    job_id = Column(GUID(), ForeignKey("publishing_jobs.id"), nullable=False, index=True)
    scheduled_for = Column(DateTime, nullable=False, index=True)
    timezone = Column(String(100), default="UTC")
    status = Column(String(50), default="PENDING")
    locked_by = Column(String(200), nullable=True)
    locked_at = Column(DateTime, nullable=True)
    missed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class PublishingPlatformResult(Base):
    __tablename__ = "publishing_platform_results"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    job_id = Column(GUID(), ForeignKey("publishing_jobs.id"), nullable=False, index=True)
    platform = Column(String(100), nullable=False)
    publication_id = Column(String(300), nullable=True)
    publication_url = Column(String(1024), nullable=True)
    visibility = Column(String(50), nullable=True)
    published_at = Column(DateTime, nullable=True)
    raw_response = Column(JSON, nullable=True)
    verified = Column(String(10), default="false")
    created_at = Column(DateTime, default=datetime.utcnow)


class PublishingVerificationRun(Base):
    __tablename__ = "publishing_verification_runs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    job_id = Column(GUID(), ForeignKey("publishing_jobs.id"), nullable=False, index=True)
    platform = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False)
    detail = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class PublishingAuditEvent(Base):
    __tablename__ = "publishing_audit_events"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    campaign_id = Column(GUID(), nullable=True)
    job_id = Column(GUID(), nullable=True)
    event_type = Column(String(100), nullable=False)
    actor_id = Column(String(200), nullable=True)
    detail = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
