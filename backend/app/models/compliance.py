import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Text, JSON
from app.models.base import Base, GUID, new_uuid


class RightsHolder(Base):
    __tablename__ = "rights_holders"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    holder_type = Column(String(50), nullable=False)
    holder_name = Column(String(300), nullable=False)
    contact_reference = Column(String(500), nullable=True)
    verification_status = Column(String(50), default="UNVERIFIED")
    created_at = Column(DateTime, default=datetime.utcnow)


class LicenseRegistry(Base):
    __tablename__ = "license_registry"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    license_name = Column(String(200), nullable=False)
    license_identifier = Column(String(200), nullable=True)
    version = Column(String(50), nullable=True)
    official_url = Column(String(1024), nullable=True)
    license_category = Column(String(100), nullable=False)
    commercial_use = Column(String(20), default="UNKNOWN")
    modification_permission = Column(String(20), default="UNKNOWN")
    attribution_required = Column(String(20), default="UNKNOWN")
    share_alike = Column(String(20), default="UNKNOWN")
    metadata_json = Column(JSON, nullable=True)
    verified_at = Column(DateTime, nullable=True)


class AssetRightsRecord(Base):
    __tablename__ = "asset_rights_records"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(String(200), nullable=False, index=True)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    rights_holder_id = Column(GUID(), ForeignKey("rights_holders.id"), nullable=True)
    license_id = Column(GUID(), ForeignKey("license_registry.id"), nullable=True)
    source_url = Column(String(1024), nullable=True)
    source_type = Column(String(100), nullable=True)
    permission_scope = Column(JSON, nullable=True)
    commercial_permission = Column(String(20), default="UNKNOWN")
    modification_permission = Column(String(20), default="UNKNOWN")
    distribution_permission = Column(String(20), default="UNKNOWN")
    expiration_date = Column(DateTime, nullable=True)
    evidence_reference = Column(Text, nullable=True)
    status = Column(String(50), default="UNKNOWN")
    reviewed_by = Column(String(200), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AssetPermissionGrant(Base):
    __tablename__ = "asset_permission_grants"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(String(200), nullable=False, index=True)
    operation = Column(String(100), nullable=False)
    permitted = Column(String(20), nullable=False)
    scope = Column(JSON, nullable=True)
    granted_by = Column(String(200), nullable=True)
    evidence_reference = Column(Text, nullable=True)
    expiration_date = Column(DateTime, nullable=True)
    revoked_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ConsentRecord(Base):
    __tablename__ = "consent_records"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    person_reference = Column(String(300), nullable=False)
    consent_type = Column(String(100), nullable=False)
    scope = Column(JSON, nullable=True)
    permitted_use = Column(JSON, nullable=True)
    commercial_permission = Column(String(20), default="UNKNOWN")
    distribution_permission = Column(String(20), default="UNKNOWN")
    consent_document_reference = Column(String(500), nullable=True)
    granted_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    revoked_at = Column(DateTime, nullable=True)
    verification_status = Column(String(50), default="UNVERIFIED")
    created_at = Column(DateTime, default=datetime.utcnow)


class PolicyRegistry(Base):
    __tablename__ = "policy_registry"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    policy_name = Column(String(200), nullable=False)
    policy_type = Column(String(100), nullable=False)
    jurisdiction = Column(String(100), nullable=False)
    source_url = Column(String(1024), nullable=True)
    version = Column(String(100), nullable=True)
    effective_from = Column(DateTime, nullable=True)
    effective_until = Column(DateTime, nullable=True)
    last_verified_at = Column(DateTime, nullable=True)
    applicability = Column(Text, nullable=True)
    status = Column(String(50), default="NEEDS_REVIEW")
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ComplianceRule(Base):
    __tablename__ = "compliance_rules"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    policy_id = Column(GUID(), ForeignKey("policy_registry.id"), nullable=True)
    rule_code = Column(String(100), nullable=False, index=True)
    rule_description = Column(Text, nullable=True)
    trigger_conditions = Column(JSON, nullable=True)
    severity = Column(String(20), default="MEDIUM")
    required_action = Column(Text, nullable=True)
    overridable = Column(String(10), default="false")
    rule_version = Column(String(50), default="1")
    enabled = Column(String(10), default="true")
    created_at = Column(DateTime, default=datetime.utcnow)


class ComplianceAssessment(Base):
    __tablename__ = "compliance_assessments"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(String(200), nullable=True, index=True)
    asset_id = Column(String(200), nullable=True, index=True)
    destination_platform = Column(String(100), nullable=True)
    jurisdiction = Column(String(100), nullable=True)
    assessment_status = Column(String(50), default="PENDING")
    assessed_at = Column(DateTime, default=datetime.utcnow)
    policy_versions = Column(JSON, nullable=True)
    result_summary = Column(JSON, nullable=True)


class ComplianceFinding(Base):
    __tablename__ = "compliance_findings"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    assessment_id = Column(GUID(), ForeignKey("compliance_assessments.id"), nullable=False, index=True)
    rule_code = Column(String(100), nullable=False)
    severity = Column(String(20), nullable=False)
    status = Column(String(50), default="OPEN")
    reason = Column(Text, nullable=True)
    evidence_references = Column(JSON, nullable=True)
    recommended_action = Column(Text, nullable=True)
    reviewer = Column(String(200), nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class DisclosureRecord(Base):
    __tablename__ = "disclosure_records"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(String(200), nullable=False, index=True)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    disclosure_type = Column(String(100), nullable=False)
    platform = Column(String(100), nullable=True)
    classification = Column(String(50), nullable=False)
    policy_reference = Column(String(200), nullable=True)
    disclosure_text = Column(Text, nullable=True)
    manual_action_required = Column(String(10), default="false")
    confirmation_status = Column(String(50), default="PENDING")
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AssetLineage(Base):
    __tablename__ = "asset_lineage"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    parent_asset_id = Column(String(200), nullable=False, index=True)
    child_asset_id = Column(String(200), nullable=False, index=True)
    relationship_type = Column(String(100), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class ContentPassport(Base):
    __tablename__ = "content_passports"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(String(200), nullable=False, index=True)
    project_id = Column(String(200), nullable=True)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    passport_version = Column(String(50), default="1")
    manifest = Column(JSON, nullable=True)
    checksum = Column(String(128), nullable=True)
    signature_reference = Column(String(200), nullable=True)
    status = Column(String(50), default="DRAFT")
    created_at = Column(DateTime, default=datetime.utcnow)


class ProvenanceSignature(Base):
    __tablename__ = "provenance_signatures"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    passport_id = Column(GUID(), ForeignKey("content_passports.id"), nullable=False, index=True)
    signing_key_reference = Column(String(200), nullable=True)
    signature_algorithm = Column(String(100), default="sha256")
    signature_value = Column(Text, nullable=True)
    verification_status = Column(String(50), default="UNVERIFIED")
    signed_at = Column(DateTime, nullable=True)


class SimilarityAssessment(Base):
    __tablename__ = "similarity_assessments"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    source_asset_id = Column(String(200), nullable=False)
    compared_asset_id = Column(String(200), nullable=False)
    similarity_type = Column(String(100), nullable=False)
    score = Column(Float, nullable=True)
    model_or_algorithm = Column(String(200), nullable=True)
    evidence_reference = Column(Text, nullable=True)
    assessment_status = Column(String(50), default="PENDING")
    created_at = Column(DateTime, default=datetime.utcnow)


class ComplianceOverride(Base):
    __tablename__ = "compliance_overrides"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    finding_id = Column(GUID(), ForeignKey("compliance_findings.id"), nullable=False, index=True)
    requested_by = Column(String(200), nullable=True)
    approved_by = Column(String(200), nullable=True)
    reason = Column(Text, nullable=True)
    decision = Column(String(50), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class LegalReviewCase(Base):
    __tablename__ = "legal_review_cases"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(String(200), nullable=True)
    asset_id = Column(String(200), nullable=True)
    case_type = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    evidence = Column(JSON, nullable=True)
    status = Column(String(50), default="OPEN")
    assigned_reviewer = Column(String(200), nullable=True)
    resolution = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)


class PolicyChangeHistory(Base):
    __tablename__ = "policy_change_history"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    policy_id = Column(GUID(), ForeignKey("policy_registry.id"), nullable=False, index=True)
    previous_version = Column(String(100), nullable=True)
    new_version = Column(String(100), nullable=True)
    change_summary = Column(Text, nullable=True)
    detected_at = Column(DateTime, default=datetime.utcnow)
    reviewed_by = Column(String(200), nullable=True)
