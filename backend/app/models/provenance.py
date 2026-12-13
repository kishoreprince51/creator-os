import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Text, JSON
from app.models.base import Base, GUID, new_uuid


class PassportVersion(Base):
    __tablename__ = "content_passport_versions"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    passport_id = Column(GUID(), ForeignKey("content_passports.id"), nullable=False, index=True)
    version_number = Column(Integer, nullable=False)
    project_id = Column(String(200), nullable=True)
    asset_id = Column(String(200), nullable=True)
    timeline_version = Column(Integer, nullable=True)
    passport_snapshot = Column(JSON, nullable=True)
    snapshot_checksum = Column(String(128), nullable=True)
    schema_version = Column(String(20), default="1")
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(String(200), nullable=True)


class AssetHashRecord(Base):
    __tablename__ = "asset_hash_records"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(String(200), nullable=False, index=True)
    asset_version = Column(Integer, default=1)
    algorithm = Column(String(20), default="sha256")
    digest = Column(String(128), nullable=True)
    file_size = Column(Integer, nullable=True)
    calculated_at = Column(DateTime, default=datetime.utcnow)
    calculation_status = Column(String(50), default="HASH_PENDING")


class AssetLineageNode(Base):
    __tablename__ = "asset_lineage_nodes"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(String(200), nullable=False, index=True)
    node_type = Column(String(50), nullable=False)
    asset_version = Column(Integer, default=1)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)


class AssetLineageEdge(Base):
    __tablename__ = "asset_lineage_edges"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    parent_node_id = Column(GUID(), ForeignKey("asset_lineage_nodes.id"), nullable=False, index=True)
    child_node_id = Column(GUID(), ForeignKey("asset_lineage_nodes.id"), nullable=False, index=True)
    relationship_type = Column(String(50), nullable=False)
    evidence_reference = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class C2PAManifest(Base):
    __tablename__ = "c2pa_manifests"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(String(200), nullable=True, index=True)
    passport_id = Column(String(200), nullable=True)
    manifest_version = Column(String(50), nullable=True)
    c2pa_spec_version = Column(String(50), nullable=True)
    sdk_version = Column(String(100), nullable=True)
    manifest_storage_reference = Column(String(1024), nullable=True)
    manifest_label = Column(String(200), nullable=True)
    signing_status = Column(String(50), default="NOT_SIGNED")
    embedding_status = Column(String(50), default="NOT_EMBEDDED")
    created_at = Column(DateTime, default=datetime.utcnow)


class C2PASigner(Base):
    __tablename__ = "c2pa_signers"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=True, index=True)
    signer_name = Column(String(200), nullable=False)
    certificate_fingerprint = Column(String(200), nullable=True)
    certificate_subject = Column(String(500), nullable=True)
    certificate_issuer = Column(String(500), nullable=True)
    key_provider = Column(String(100), default="LOCAL_TEST")
    environment = Column(String(50), default="DEVELOPMENT")
    status = Column(String(50), default="ACTIVE")
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class C2PAVerificationRun(Base):
    __tablename__ = "c2pa_verification_runs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(String(200), nullable=True)
    manifest_id = Column(GUID(), ForeignKey("c2pa_manifests.id"), nullable=True)
    sdk_version = Column(String(100), nullable=True)
    verification_configuration = Column(JSON, nullable=True)
    manifest_status = Column(String(50), default="NOT_CHECKED")
    signature_status = Column(String(50), default="NOT_CHECKED")
    binding_status = Column(String(50), default="NOT_CHECKED")
    trust_status = Column(String(50), default="NOT_EVALUATED")
    revocation_status = Column(String(50), default="NOT_CHECKED")
    ingredient_status = Column(String(50), default="NOT_CHECKED")
    overall_status = Column(String(50), default="INCOMPLETE")
    report = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class C2PAIngredient(Base):
    __tablename__ = "c2pa_ingredients"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    manifest_id = Column(GUID(), ForeignKey("c2pa_manifests.id"), nullable=False, index=True)
    ingredient_asset_id = Column(String(200), nullable=True)
    ingredient_hash = Column(String(128), nullable=True)
    relationship_type = Column(String(50), default="INGREDIENT")
    verification_status = Column(String(50), default="NOT_CHECKED")


class SigningOperation(Base):
    __tablename__ = "signing_operations"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(String(200), nullable=True)
    signer_id = Column(GUID(), ForeignKey("c2pa_signers.id"), nullable=True)
    status = Column(String(50), default="PENDING")
    operation_reference = Column(String(500), nullable=True)
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    error_details = Column(Text, nullable=True)


class ProvenanceEvent(Base):
    __tablename__ = "provenance_events"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    passport_id = Column(String(200), nullable=True, index=True)
    asset_id = Column(String(200), nullable=True, index=True)
    event_type = Column(String(100), nullable=False)
    actor_id = Column(String(200), nullable=True)
    event_payload = Column(JSON, nullable=True)
    previous_event_hash = Column(String(128), nullable=True)
    event_hash = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class VerificationReport(Base):
    __tablename__ = "verification_reports"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    asset_id = Column(String(200), nullable=True)
    passport_id = Column(String(200), nullable=True)
    report_type = Column(String(50), default="JSON")
    report_version = Column(String(20), default="1")
    report_storage_reference = Column(String(1024), nullable=True)
    report_checksum = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class KeyRotationEvent(Base):
    __tablename__ = "key_rotation_events"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    signer_id = Column(GUID(), ForeignKey("c2pa_signers.id"), nullable=False, index=True)
    previous_certificate_fingerprint = Column(String(200), nullable=True)
    new_certificate_fingerprint = Column(String(200), nullable=True)
    rotation_reason = Column(Text, nullable=True)
    approved_by = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
