import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Text, JSON
from app.models.base import Base, GUID, new_uuid


class CreativeBrief(Base):
    __tablename__ = "script_briefs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    project_id = Column(String(200), nullable=True, index=True)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    content_mode = Column(String(50), nullable=False)
    topic = Column(Text, nullable=False)
    audience = Column(String(300), nullable=True)
    intent = Column(String(100), nullable=True)
    target_platform = Column(String(100), nullable=True)
    language = Column(String(50), default="en")
    region = Column(String(100), nullable=True)
    duration_target = Column(Integer, nullable=True)
    tone = Column(String(100), nullable=True)
    format = Column(String(100), nullable=True)
    requirements = Column(JSON, nullable=True)
    exclusions = Column(JSON, nullable=True)
    status = Column(String(50), default="DRAFT")
    created_at = Column(DateTime, default=datetime.utcnow)


class ResearchPlan(Base):
    __tablename__ = "research_plans"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    brief_id = Column(GUID(), ForeignKey("creative_briefs.id"), nullable=False, index=True)
    research_questions = Column(JSON, nullable=True)
    source_requirements = Column(JSON, nullable=True)
    freshness_requirements = Column(JSON, nullable=True)
    status = Column(String(50), default="PLANNED")
    created_at = Column(DateTime, default=datetime.utcnow)


class ScriptSource(Base):
    __tablename__ = "script_sources"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    research_run_id = Column(String(200), nullable=True)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    source_title = Column(String(500), nullable=True)
    source_url = Column(String(1024), nullable=True)
    publisher = Column(String(300), nullable=True)
    author = Column(String(300), nullable=True)
    publication_date = Column(DateTime, nullable=True)
    updated_date = Column(DateTime, nullable=True)
    retrieved_at = Column(DateTime, default=datetime.utcnow)
    source_type = Column(String(50), default="UNKNOWN")
    source_quality = Column(String(50), default="UNKNOWN")
    licensing_status = Column(String(50), default="UNKNOWN")
    verification_status = Column(String(50), default="UNVERIFIED")
    created_at = Column(DateTime, default=datetime.utcnow)


class EvidenceRecord(Base):
    __tablename__ = "evidence_records"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    source_id = Column(GUID(), ForeignKey("script_sources.id"), nullable=False, index=True)
    evidence_text_reference = Column(Text, nullable=True)
    source_location = Column(String(500), nullable=True)
    evidence_type = Column(String(50), nullable=True)
    strength = Column(String(50), default="UNKNOWN")
    limitations = Column(Text, nullable=True)
    retrieval_metadata = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ResearchClaim(Base):
    __tablename__ = "research_claims"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    project_id = Column(String(200), nullable=True, index=True)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    claim_text = Column(Text, nullable=False)
    claim_type = Column(String(50), default="FACT")
    time_sensitivity = Column(String(50), default="STABLE")
    verification_status = Column(String(50), default="UNVERIFIED")
    evidence_strength = Column(String(50), default="UNKNOWN")
    limitations = Column(Text, nullable=True)
    reviewer_status = Column(String(50), default="PENDING")
    created_at = Column(DateTime, default=datetime.utcnow)


class ClaimEvidenceLink(Base):
    __tablename__ = "claim_evidence_links"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    claim_id = Column(GUID(), ForeignKey("research_claims.id"), nullable=False, index=True)
    evidence_id = Column(GUID(), ForeignKey("evidence_records.id"), nullable=False, index=True)
    relationship_type = Column(String(50), default="SUPPORTS")
    support_strength = Column(String(50), default="UNKNOWN")
    reviewer_notes = Column(Text, nullable=True)


class ClaimConflict(Base):
    __tablename__ = "claim_conflicts"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    claim_id = Column(GUID(), ForeignKey("research_claims.id"), nullable=False, index=True)
    conflicting_claim_id = Column(GUID(), ForeignKey("research_claims.id"), nullable=True)
    evidence_reference = Column(Text, nullable=True)
    conflict_description = Column(Text, nullable=True)
    resolution_status = Column(String(50), default="OPEN")


class ScriptDocument(Base):
    __tablename__ = "script_documents"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    project_id = Column(String(200), nullable=True, index=True)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    brief_id = Column(GUID(), ForeignKey("creative_briefs.id"), nullable=True)
    script_version = Column(Integer, default=1)
    parent_version_id = Column(GUID(), ForeignKey("script_documents.id"), nullable=True)
    script_content = Column(Text, nullable=True)
    outline = Column(JSON, nullable=True)
    language = Column(String(50), default="en")
    model_metadata = Column(JSON, nullable=True)
    status = Column(String(50), default="DRAFT")
    created_at = Column(DateTime, default=datetime.utcnow)


class ScriptScene(Base):
    __tablename__ = "script_scenes"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    script_id = Column(GUID(), ForeignKey("script_documents.id"), nullable=False, index=True)
    scene_number = Column(Integer, nullable=False)
    narration = Column(Text, nullable=True)
    dialogue = Column(Text, nullable=True)
    visual_direction = Column(Text, nullable=True)
    duration = Column(Float, nullable=True)
    scene_metadata = Column(JSON, nullable=True)


class ScriptSceneClaim(Base):
    __tablename__ = "script_scene_claims"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    scene_id = Column(GUID(), ForeignKey("script_scenes.id"), nullable=False, index=True)
    claim_id = Column(GUID(), ForeignKey("research_claims.id"), nullable=False, index=True)


class ScriptCitation(Base):
    __tablename__ = "script_citations"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    script_id = Column(GUID(), ForeignKey("script_documents.id"), nullable=False, index=True)
    scene_id = Column(GUID(), ForeignKey("script_scenes.id"), nullable=True)
    source_id = Column(GUID(), ForeignKey("script_sources.id"), nullable=True)
    citation_position = Column(String(100), nullable=True)
    attribution_text = Column(Text, nullable=True)


class FactCheckRun(Base):
    __tablename__ = "fact_check_runs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    script_id = Column(GUID(), ForeignKey("script_documents.id"), nullable=False, index=True)
    script_version = Column(Integer, nullable=True)
    model_id = Column(String(200), nullable=True)
    provider_id = Column(String(200), nullable=True)
    status = Column(String(50), default="PENDING")
    summary = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class FactCheckFinding(Base):
    __tablename__ = "fact_check_findings"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    fact_check_run_id = Column(GUID(), ForeignKey("fact_check_runs.id"), nullable=False, index=True)
    claim_id = Column(GUID(), ForeignKey("research_claims.id"), nullable=True)
    finding_type = Column(String(50), nullable=False)
    severity = Column(String(20), nullable=False)
    explanation = Column(Text, nullable=True)
    supporting_evidence = Column(JSON, nullable=True)
    recommended_correction = Column(Text, nullable=True)


class EditorialEvaluation(Base):
    __tablename__ = "editorial_evaluations"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    script_id = Column(GUID(), ForeignKey("script_documents.id"), nullable=False, index=True)
    script_version = Column(Integer, nullable=True)
    evaluation_metrics = Column(JSON, nullable=True)
    limitations = Column(Text, nullable=True)
    reviewer = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ScriptApproval(Base):
    __tablename__ = "script_approvals"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    script_id = Column(GUID(), ForeignKey("script_documents.id"), nullable=False, index=True)
    script_version = Column(Integer, nullable=True)
    reviewer_id = Column(String(200), nullable=True)
    approval_status = Column(String(50), nullable=False)
    comments = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ScriptRevisionHistory(Base):
    __tablename__ = "script_revision_history"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    script_id = Column(GUID(), ForeignKey("script_documents.id"), nullable=False, index=True)
    previous_version = Column(Integer, nullable=True)
    new_version = Column(Integer, nullable=True)
    changes = Column(JSON, nullable=True)
    changed_by = Column(String(200), nullable=True)
    revision_reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
