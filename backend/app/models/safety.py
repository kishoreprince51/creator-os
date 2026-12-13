import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Text, JSON
from app.models.base import Base, GUID, new_uuid


class SafetyPolicyRegistry(Base):
    __tablename__ = "safety_policy_registry"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    policy_name = Column(String(200), nullable=False)
    platform = Column(String(100), nullable=False)
    jurisdiction = Column(String(100), nullable=False)
    policy_version = Column(String(100), nullable=True)
    official_source_url = Column(String(1024), nullable=True)
    effective_date = Column(DateTime, nullable=True)
    verified_at = Column(DateTime, nullable=True)
    status = Column(String(50), default="NEEDS_REVIEW")
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class SafetyRule(Base):
    __tablename__ = "safety_rules"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    policy_id = Column(GUID(), ForeignKey("safety_policy_registry.id"), nullable=True)
    category = Column(String(100), nullable=False)
    rule_code = Column(String(100), nullable=False, index=True)
    description = Column(Text, nullable=True)
    severity = Column(String(20), default="MEDIUM")
    required_action = Column(String(50), default="REVIEW")
    context_exceptions = Column(JSON, nullable=True)
    enabled = Column(String(10), default="true")
    created_at = Column(DateTime, default=datetime.utcnow)


class SafetyAssessment(Base):
    __tablename__ = "safety_assessments"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(String(200), nullable=True, index=True)
    asset_id = Column(String(200), nullable=True, index=True)
    assessment_stage = Column(String(50), nullable=False)
    overall_status = Column(String(50), default="PENDING")
    overall_severity = Column(String(20), default="NONE")
    model_version = Column(String(200), nullable=True)
    policy_versions = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class SafetyFinding(Base):
    __tablename__ = "safety_findings"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    assessment_id = Column(GUID(), ForeignKey("safety_assessments.id"), nullable=False, index=True)
    category = Column(String(100), nullable=False)
    severity = Column(String(20), nullable=False)
    confidence = Column(Float, nullable=True)
    evidence_type = Column(String(50), nullable=True)
    evidence_reference = Column(Text, nullable=True)
    timestamp_start = Column(Float, nullable=True)
    timestamp_end = Column(Float, nullable=True)
    reason_code = Column(String(100), nullable=True)
    recommended_action = Column(String(50), nullable=True)
    review_status = Column(String(50), default="OPEN")
    created_at = Column(DateTime, default=datetime.utcnow)


class SafetyIncident(Base):
    __tablename__ = "safety_incidents"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(String(200), nullable=True)
    asset_id = Column(String(200), nullable=True)
    incident_type = Column(String(100), nullable=False)
    severity = Column(String(20), nullable=False)
    incident_status = Column(String(50), default="OPEN")
    containment_status = Column(String(50), default="NONE")
    assigned_reviewer = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)


class SafetyQuarantine(Base):
    __tablename__ = "safety_quarantine"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(String(200), nullable=False, index=True)
    incident_id = Column(GUID(), ForeignKey("safety_incidents.id"), nullable=True)
    quarantine_reason = Column(Text, nullable=True)
    storage_reference = Column(String(500), nullable=True)
    access_restriction = Column(String(100), default="RESTRICTED")
    retention_policy = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class SafetyReview(Base):
    __tablename__ = "safety_reviews"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    assessment_id = Column(GUID(), ForeignKey("safety_assessments.id"), nullable=False, index=True)
    reviewer_id = Column(String(200), nullable=True)
    decision = Column(String(50), nullable=False)
    justification = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class SafetyRemediation(Base):
    __tablename__ = "safety_remediation"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    project_id = Column(String(200), nullable=True)
    original_asset_id = Column(String(200), nullable=True)
    replacement_asset_id = Column(String(200), nullable=True)
    remediation_type = Column(String(100), nullable=True)
    remediation_status = Column(String(50), default="PENDING")
    created_at = Column(DateTime, default=datetime.utcnow)


class SafetyGateEvent(Base):
    __tablename__ = "safety_gate_events"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    project_id = Column(String(200), nullable=True)
    asset_id = Column(String(200), nullable=True)
    gate_name = Column(String(100), nullable=False)
    previous_status = Column(String(50), nullable=True)
    new_status = Column(String(50), nullable=False)
    trigger_reason = Column(Text, nullable=True)
    event_timestamp = Column(DateTime, default=datetime.utcnow)


class SafetyModelRegistry(Base):
    __tablename__ = "safety_model_registry"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    provider = Column(String(200), nullable=False)
    model_name = Column(String(200), nullable=False)
    model_version = Column(String(100), nullable=True)
    supported_categories = Column(JSON, nullable=True)
    supported_languages = Column(JSON, nullable=True)
    privacy_terms = Column(Text, nullable=True)
    license = Column(String(200), nullable=True)
    enabled = Column(String(10), default="true")
    last_verified_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
