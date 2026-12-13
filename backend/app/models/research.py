from sqlalchemy import Column, String, Text, Integer, ForeignKey, JSON, DateTime, Boolean, Float
from sqlalchemy.orm import relationship

from app.models.base import GUID, new_uuid, TimestampMixin, Base, utcnow


class ResearchSource(Base, TimestampMixin):
    __tablename__ = "research_sources"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    source_type = Column(String(64), nullable=False, index=True)
    base_url = Column(String(512), nullable=True)
    connector_type = Column(String(64), nullable=False)
    access_method = Column(String(64), nullable=True)
    authentication_required = Column(Boolean, default=False, nullable=False)
    terms_url = Column(String(512), nullable=True)
    usage_policy = Column(Text, nullable=True)
    retention_policy = Column(Text, nullable=True)
    enabled = Column(Boolean, default=True, nullable=False)
    last_verified_at = Column(String(64), nullable=True)
    last_success_at = Column(String(64), nullable=True)
    last_error = Column(Text, nullable=True)


class ResearchRun(Base, TimestampMixin):
    __tablename__ = "research_runs"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    initiated_by = Column(String(128), nullable=True)
    project_id = Column(GUID(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    research_type = Column(String(64), nullable=False, index=True)
    query = Column(Text, nullable=False)
    date_from = Column(String(64), nullable=True)
    date_to = Column(String(64), nullable=True)
    status = Column(String(32), default="RECEIVED", nullable=False, index=True)
    started_at = Column(String(64), nullable=True)
    completed_at = Column(String(64), nullable=True)
    summary = Column(Text, nullable=True)
    error_details = Column(JSON, default=dict, nullable=False)


class ResearchQuery(Base, TimestampMixin):
    __tablename__ = "research_queries"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    research_run_id = Column(GUID(), ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    source_id = Column(GUID(), ForeignKey("research_sources.id", ondelete="SET NULL"), nullable=True, index=True)
    query_text = Column(Text, nullable=False)
    search_window = Column(String(64), nullable=True)
    execution_status = Column(String(32), default="PENDING", nullable=False)
    result_count = Column(Integer, default=0, nullable=False)


class ResearchFinding(Base, TimestampMixin):
    __tablename__ = "research_findings"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    research_run_id = Column(GUID(), ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    source_id = Column(GUID(), ForeignKey("research_sources.id", ondelete="SET NULL"), nullable=True, index=True)
    external_id = Column(String(255), nullable=True, index=True)
    title = Column(String(500), nullable=False)
    canonical_url = Column(String(1024), nullable=True)
    author = Column(String(255), nullable=True)
    published_at = Column(String(64), nullable=True)
    updated_at = Column(String(64), nullable=True)
    retrieved_at = Column(String(64), nullable=True)
    content_summary = Column(Text, nullable=True)
    evidence_type = Column(String(64), nullable=True)
    confidence = Column(String(16), nullable=True)
    relevance_score = Column(Float, default=0.0, nullable=False)
    raw_metadata = Column(JSON, default=dict, nullable=False)
    deduplication_key = Column(String(255), nullable=True, index=True)


class Repository(Base, TimestampMixin):
    __tablename__ = "repositories"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    external_id = Column(String(128), nullable=True, unique=True, index=True)
    full_name = Column(String(255), nullable=False, unique=True, index=True)
    owner = Column(String(255), nullable=True)
    url = Column(String(1024), nullable=False)
    description = Column(Text, nullable=True)
    created_at_source = Column(String(64), nullable=True)
    updated_at_source = Column(String(64), nullable=True)
    pushed_at_source = Column(String(64), nullable=True)
    license_metadata = Column(JSON, default=dict, nullable=False)
    primary_language = Column(String(64), nullable=True)
    stars = Column(Integer, default=0, nullable=False)
    forks = Column(Integer, default=0, nullable=False)
    topics = Column(JSON, default=list, nullable=False)
    latest_release = Column(String(128), nullable=True)
    last_inspected_at = Column(String(64), nullable=True)


class RepositoryEvaluation(Base, TimestampMixin):
    __tablename__ = "repository_evaluations"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    repository_id = Column(GUID(), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True)
    research_run_id = Column(GUID(), ForeignKey("research_runs.id", ondelete="SET NULL"), nullable=True, index=True)
    relevance_score = Column(Float, default=0.0, nullable=False)
    maintenance_score = Column(Float, default=0.0, nullable=False)
    license_score = Column(Float, default=0.0, nullable=False)
    capability_score = Column(Float, default=0.0, nullable=False)
    documentation_score = Column(Float, default=0.0, nullable=False)
    security_score = Column(Float, default=0.0, nullable=False)
    hardware_score = Column(Float, default=0.0, nullable=False)
    integration_score = Column(Float, default=0.0, nullable=False)
    total_score = Column(Float, default=0.0, nullable=False)
    recommendation = Column(String(32), nullable=True)
    reasoning = Column(Text, nullable=True)
    reviewer = Column(String(128), nullable=True)
    reviewed_at = Column(String(64), nullable=True)


class ModelCatalog(Base, TimestampMixin):
    __tablename__ = "model_catalog"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    source_id = Column(GUID(), ForeignKey("research_sources.id", ondelete="SET NULL"), nullable=True, index=True)
    model_id = Column(String(255), nullable=False, unique=True, index=True)
    model_url = Column(String(1024), nullable=False)
    owner = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    pipeline_tag = Column(String(128), nullable=True)
    library_name = Column(String(128), nullable=True)
    license_metadata = Column(JSON, default=dict, nullable=False)
    model_size = Column(String(64), nullable=True)
    hardware_requirements = Column(JSON, default=dict, nullable=False)
    last_modified = Column(String(64), nullable=True)
    evaluation_status = Column(String(32), default="UNREVIEWED", nullable=False)


class ResearchReport(Base, TimestampMixin):
    __tablename__ = "research_reports"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    research_run_id = Column(GUID(), ForeignKey("research_runs.id", ondelete="SET NULL"), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    executive_summary = Column(Text, nullable=True)
    findings = Column(JSON, default=list, nullable=False)
    recommendations = Column(JSON, default=list, nullable=False)
    limitations = Column(JSON, default=list, nullable=False)
    generated_at = Column(String(64), nullable=True)
    reviewed_at = Column(String(64), nullable=True)
    approval_status = Column(String(32), default="PENDING", nullable=False)


class ResearchEvidence(Base, TimestampMixin):
    __tablename__ = "research_evidence"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    finding_id = Column(GUID(), ForeignKey("research_findings.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_url = Column(String(1024), nullable=False)
    evidence_type = Column(String(64), nullable=True)
    excerpt = Column(Text, nullable=True)
    retrieved_at = Column(String(64), nullable=True)
    verification_status = Column(String(32), default="UNVERIFIED", nullable=False)


class SourcePermission(Base, TimestampMixin):
    __tablename__ = "source_permissions"

    id = Column(GUID(), primary_key=True, default=new_uuid)
    source_id = Column(GUID(), ForeignKey("research_sources.id", ondelete="CASCADE"), nullable=False, index=True)
    permission_type = Column(String(64), nullable=False)
    permission_status = Column(String(32), default="UNKNOWN", nullable=False)
    applicable_terms = Column(Text, nullable=True)
    expiry_date = Column(String(64), nullable=True)
    reviewed_by = Column(String(128), nullable=True)
    reviewed_at = Column(String(64), nullable=True)
