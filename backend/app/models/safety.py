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


class ModerationPolicyVersion(Base):
    __tablename__ = "moderation_policy_versions"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=True, index=True)
    policy_key = Column(String(100), nullable=False, index=True)
    policy_name = Column(String(200), nullable=False)
    version = Column(String(50), nullable=False)
    status = Column(String(50), default="ACTIVE")
    official_source_url = Column(String(1024), nullable=True)
    effective_date = Column(DateTime, nullable=True)
    verified_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ModerationCategory(Base):
    __tablename__ = "moderation_categories"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    policy_version_id = Column(GUID(), ForeignKey("moderation_policy_versions.id"), nullable=False, index=True)
    category_key = Column(String(100), nullable=False, index=True)
    display_name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    default_severity = Column(String(10), default="S2")
    hard_block = Column(String(10), default="false")
    context_allowed = Column(String(10), default="true")
    created_at = Column(DateTime, default=datetime.utcnow)


class ModerationRule(Base):
    __tablename__ = "moderation_rules"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    policy_version_id = Column(GUID(), ForeignKey("moderation_policy_versions.id"), nullable=False, index=True)
    category_key = Column(String(100), nullable=False, index=True)
    rule_code = Column(String(100), nullable=False, index=True)
    description = Column(Text, nullable=True)
    pattern = Column(String(500), nullable=False)
    severity = Column(String(10), default="S2")
    action = Column(String(50), default="FLAG_FOR_REVIEW")
    context_exemptions = Column(JSON, nullable=True)
    requires_human_review = Column(String(10), default="true")
    enabled = Column(String(10), default="true")
    created_at = Column(DateTime, default=datetime.utcnow)


class ModerationRun(Base):
    __tablename__ = "moderation_runs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(String(200), nullable=True, index=True)
    asset_id = Column(String(200), nullable=True, index=True)
    passport_id = Column(String(200), nullable=True)
    stage = Column(String(50), nullable=False)
    content_checksum = Column(String(128), nullable=True)
    asset_version = Column(Integer, default=1)
    policy_version = Column(String(50), nullable=True)
    decision = Column(String(50), default="INSUFFICIENT_EVIDENCE")
    severity = Column(String(10), default="S0")
    provider = Column(String(100), default="local-rules")
    model_name = Column(String(200), default="creatoros-moderation-rules")
    model_version = Column(String(100), default="1.0")
    status = Column(String(50), default="DECISION_PENDING")
    created_by = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ModerationFinding(Base):
    __tablename__ = "moderation_findings"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    run_id = Column(GUID(), ForeignKey("moderation_runs.id"), nullable=False, index=True)
    category_key = Column(String(100), nullable=False)
    severity = Column(String(10), nullable=False)
    confidence = Column(Float, nullable=True)
    evidence_type = Column(String(50), nullable=True)
    evidence_reference = Column(Text, nullable=True)
    location = Column(String(200), nullable=True)
    rule_code = Column(String(100), nullable=True)
    policy_version = Column(String(50), nullable=True)
    explanation = Column(Text, nullable=True)
    recommended_action = Column(String(50), nullable=True)
    review_status = Column(String(50), default="OPEN")
    created_at = Column(DateTime, default=datetime.utcnow)


class ModerationAssetResult(Base):
    __tablename__ = "moderation_asset_results"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    run_id = Column(GUID(), ForeignKey("moderation_runs.id"), nullable=False, index=True)
    asset_id = Column(String(200), nullable=True)
    asset_type = Column(String(50), nullable=True)
    checksum = Column(String(128), nullable=True)
    result_status = Column(String(50), default="NOT_CHECKED")
    detail = Column(JSON, nullable=True)


class ModerationDecision(Base):
    __tablename__ = "moderation_decisions"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    run_id = Column(GUID(), ForeignKey("moderation_runs.id"), nullable=False, index=True)
    decision = Column(String(50), nullable=False)
    rationale = Column(Text, nullable=True)
    decided_by = Column(String(200), nullable=True)
    is_override = Column(String(10), default="false")
    created_at = Column(DateTime, default=datetime.utcnow)


class ModerationReview(Base):
    __tablename__ = "moderation_reviews"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    run_id = Column(GUID(), ForeignKey("moderation_runs.id"), nullable=False, index=True)
    reviewer_id = Column(String(200), nullable=True)
    action = Column(String(50), nullable=False)
    justification = Column(Text, nullable=True)
    second_review = Column(String(10), default="false")
    created_at = Column(DateTime, default=datetime.utcnow)


class ModerationAppeal(Base):
    __tablename__ = "moderation_appeals"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    run_id = Column(GUID(), ForeignKey("moderation_runs.id"), nullable=False, index=True)
    appellant_id = Column(String(200), nullable=True)
    reason = Column(Text, nullable=False)
    status = Column(String(50), default="OPEN")
    reviewed_by = Column(String(200), nullable=True)
    outcome = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ModerationRemediationAction(Base):
    __tablename__ = "moderation_remediation_actions"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    run_id = Column(GUID(), ForeignKey("moderation_runs.id"), nullable=True, index=True)
    project_id = Column(String(200), nullable=True)
    asset_id = Column(String(200), nullable=True)
    remediation_type = Column(String(100), nullable=False)
    instructions = Column(Text, nullable=True)
    status = Column(String(50), default="PENDING")
    new_asset_id = Column(String(200), nullable=True)
    created_by = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class PlatformPolicySource(Base):
    __tablename__ = "platform_policy_sources"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    platform = Column(String(100), nullable=False)
    policy_title = Column(String(300), nullable=False)
    official_source_url = Column(String(1024), nullable=False)
    retrieval_status = Column(String(50), default="NOT_VERIFIED")
    last_verified_at = Column(DateTime, nullable=True)
    verified_by = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class PlatformPolicyVersion(Base):
    __tablename__ = "platform_policy_versions"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    source_id = Column(GUID(), ForeignKey("platform_policy_sources.id"), nullable=False, index=True)
    version = Column(String(100), nullable=True)
    effective_date = Column(DateTime, nullable=True)
    status = Column(String(50), default="NEEDS_REVIEW")
    policy_snapshot = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)




class PlatformPolicyRule(Base):
    __tablename__ = "platform_policy_rules"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    policy_version_id = Column(GUID(), ForeignKey("platform_policy_versions.id"), nullable=False, index=True)
    rule_code = Column(String(100), nullable=False)
    category_key = Column(String(100), nullable=True)
    interpretation = Column(Text, nullable=True)
    action = Column(String(50), default="UNKNOWN")
    status = Column(String(50), default="UNKNOWN")


class ModerationGateEvent(Base):
    __tablename__ = "moderation_gate_events"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(String(200), nullable=True)
    asset_id = Column(String(200), nullable=True)
    gate_name = Column(String(100), nullable=False)
    decision = Column(String(50), nullable=False)
    reason = Column(Text, nullable=True)
    asset_checksum = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ModerationAuditEvent(Base):
    __tablename__ = "moderation_audit_events"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    run_id = Column(GUID(), nullable=True)
    event_type = Column(String(100), nullable=False)
    actor_id = Column(String(200), nullable=True)
    detail = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
