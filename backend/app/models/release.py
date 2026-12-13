import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Text, JSON
from app.models.base import Base, GUID, new_uuid


class ReleaseClearanceRun(Base):
    __tablename__ = "release_clearance_runs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(String(200), nullable=True, index=True)
    asset_id = Column(String(200), nullable=False, index=True)
    asset_version = Column(Integer, default=1)
    checksum = Column(String(128), nullable=False, index=True)
    passport_id = Column(String(200), nullable=True)
    passport_version = Column(Integer, nullable=True)
    rights_assessment_id = Column(String(200), nullable=True)
    moderation_run_id = Column(String(200), nullable=True)
    qa_report_id = Column(String(200), nullable=True)
    destination = Column(String(100), nullable=False)
    destination_account_id = Column(String(200), nullable=False)
    policy_version = Column(String(100), nullable=True)
    fingerprint = Column(String(128), nullable=True)
    decision = Column(String(50), default="DRAFT")
    status = Column(String(50), default="DRAFT")
    summary = Column(Text, nullable=True)
    created_by = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=True)


class ReleaseClearanceItem(Base):
    __tablename__ = "release_clearance_items"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    run_id = Column(GUID(), ForeignKey("release_clearance_runs.id"), nullable=False, index=True)
    check_key = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False)
    decision = Column(String(50), nullable=False)
    evidence_reference = Column(String(1024), nullable=True)
    source_id = Column(String(200), nullable=True)
    detail = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ReleaseClearanceDecision(Base):
    __tablename__ = "release_clearance_decisions"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    run_id = Column(GUID(), ForeignKey("release_clearance_runs.id"), nullable=False, index=True)
    decision = Column(String(50), nullable=False)
    rationale = Column(Text, nullable=True)
    actor_id = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ReleaseClearanceDependency(Base):
    __tablename__ = "release_clearance_dependencies"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    run_id = Column(GUID(), ForeignKey("release_clearance_runs.id"), nullable=False, index=True)
    dependency_key = Column(String(100), nullable=False)
    dependency_value = Column(String(500), nullable=True)
    active = Column(String(10), default="true")
    created_at = Column(DateTime, default=datetime.utcnow)


class ReleaseClearanceInvalidation(Base):
    __tablename__ = "release_clearance_invalidations"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    run_id = Column(GUID(), ForeignKey("release_clearance_runs.id"), nullable=False, index=True)
    reason = Column(Text, nullable=False)
    previous_fingerprint = Column(String(128), nullable=True)
    new_fingerprint = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class DestinationClearanceResult(Base):
    __tablename__ = "destination_clearance_results"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    run_id = Column(GUID(), ForeignKey("release_clearance_runs.id"), nullable=False, index=True)
    destination = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False)
    content_eligible = Column(String(50), default="UNKNOWN")
    account_authorized = Column(String(50), default="UNKNOWN")
    api_capability = Column(String(50), default="UNKNOWN")
    upload_ready = Column(String(50), default="UNKNOWN")
    blockers = Column(JSON, nullable=True)
    obligations = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class DestinationAccountEligibility(Base):
    __tablename__ = "destination_account_eligibility"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    platform = Column(String(100), nullable=False, index=True)
    account_id = Column(String(200), nullable=False, index=True)
    account_type = Column(String(100), nullable=True)
    authorization_status = Column(String(50), default="NOT_AUTHORIZED")
    permissions = Column(JSON, nullable=True)
    api_access_status = Column(String(50), default="NOT_CONFIGURED")
    app_review_status = Column(String(50), default="NOT_APPLICABLE")
    last_verified_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ReleaseApproval(Base):
    __tablename__ = "release_approvals"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    run_id = Column(GUID(), ForeignKey("release_clearance_runs.id"), nullable=False, index=True)
    destination = Column(String(100), nullable=False)
    asset_id = Column(String(200), nullable=False)
    asset_version = Column(Integer, default=1)
    checksum = Column(String(128), nullable=False)
    decision = Column(String(50), nullable=False)
    approved_by = Column(String(200), nullable=True)
    explanation = Column(Text, nullable=True)
    approved_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=True)
    revoked_at = Column(DateTime, nullable=True)


class ReleaseException(Base):
    __tablename__ = "release_exceptions"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    run_id = Column(GUID(), ForeignKey("release_clearance_runs.id"), nullable=False, index=True)
    scope = Column(String(200), nullable=False)
    policy_basis = Column(Text, nullable=True)
    explanation = Column(Text, nullable=True)
    approved_by = Column(String(200), nullable=True)
    status = Column(String(50), default="ACTIVE")
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ReleaseEvidencePackage(Base):
    __tablename__ = "release_evidence_packages"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    run_id = Column(GUID(), ForeignKey("release_clearance_runs.id"), nullable=False, index=True)
    destination = Column(String(100), nullable=False)
    storage_reference = Column(String(1024), nullable=True)
    checksum = Column(String(128), nullable=True)
    package_version = Column(String(20), default="1")
    created_at = Column(DateTime, default=datetime.utcnow)


class ReleaseEvidenceItem(Base):
    __tablename__ = "release_evidence_items"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    package_id = Column(GUID(), ForeignKey("release_evidence_packages.id"), nullable=False, index=True)
    item_key = Column(String(100), nullable=False)
    reference = Column(String(1024), nullable=True)
    checksum = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ReleaseAuthorization(Base):
    __tablename__ = "release_authorizations"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    run_id = Column(GUID(), ForeignKey("release_clearance_runs.id"), nullable=True, index=True)
    clearance_id = Column(String(200), nullable=True)
    asset_id = Column(String(200), nullable=False)
    asset_version = Column(Integer, default=1)
    checksum = Column(String(128), nullable=False)
    destination = Column(String(100), nullable=False)
    destination_account_id = Column(String(200), nullable=False)
    authorized = Column(String(10), default="false")
    decision = Column(String(50), nullable=False)
    blockers = Column(JSON, nullable=True)
    obligations = Column(JSON, nullable=True)
    evidence_package_id = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=True)


class ReleaseAuditEvent(Base):
    __tablename__ = "release_audit_events"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    run_id = Column(GUID(), nullable=True, index=True)
    event_type = Column(String(100), nullable=False)
    actor_id = Column(String(200), nullable=True)
    detail = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
