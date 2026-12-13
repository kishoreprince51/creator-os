import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Text, JSON
from app.models.base import Base, GUID, new_uuid


class AIModel(Base):
    __tablename__ = "ai_models"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    model_name = Column(String(300), nullable=False)
    model_family = Column(String(200), nullable=True)
    developer = Column(String(200), nullable=True)
    repository_url = Column(String(1024), nullable=True)
    model_card_url = Column(String(1024), nullable=True)
    documentation_url = Column(String(1024), nullable=True)
    model_version = Column(String(100), nullable=True)
    release_date = Column(DateTime, nullable=True)
    capabilities = Column(JSON, nullable=True)
    architecture = Column(String(200), nullable=True)
    technical_metadata = Column(JSON, nullable=True)
    availability_status = Column(String(50), default="UNKNOWN")
    last_verified_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AIModelLicense(Base):
    __tablename__ = "ai_model_licenses"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    model_id = Column(GUID(), ForeignKey("ai_models.id"), nullable=False, index=True)
    license_name = Column(String(200), nullable=True)
    license_version = Column(String(50), nullable=True)
    license_url = Column(String(1024), nullable=True)
    commercial_use_status = Column(String(50), default="UNKNOWN")
    modification_status = Column(String(50), default="UNKNOWN")
    attribution_requirements = Column(Text, nullable=True)
    restrictions = Column(JSON, nullable=True)
    evidence_reference = Column(Text, nullable=True)
    review_status = Column(String(50), default="PENDING")
    reviewed_at = Column(DateTime, nullable=True)


class AIProvider(Base):
    __tablename__ = "ai_providers"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    provider_name = Column(String(200), nullable=False)
    provider_type = Column(String(100), nullable=False)
    official_url = Column(String(1024), nullable=True)
    documentation_url = Column(String(1024), nullable=True)
    region = Column(String(100), nullable=True)
    authentication_type = Column(String(100), nullable=True)
    base_endpoint = Column(String(1024), nullable=True)
    status = Column(String(50), default="NOT_CONFIGURED")
    enabled_by_boss = Column(String(10), default="false")
    last_health_check = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ProviderModelSupport(Base):
    __tablename__ = "provider_model_support"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    provider_id = Column(GUID(), ForeignKey("ai_providers.id"), nullable=False, index=True)
    model_id = Column(GUID(), ForeignKey("ai_models.id"), nullable=False, index=True)
    supported_capabilities = Column(JSON, nullable=True)
    input_limits = Column(JSON, nullable=True)
    output_limits = Column(JSON, nullable=True)
    rate_limits = Column(JSON, nullable=True)
    concurrency_limits = Column(JSON, nullable=True)
    availability = Column(String(50), default="UNKNOWN")
    verification_status = Column(String(50), default="UNVERIFIED")


class ProviderTermsHistory(Base):
    __tablename__ = "provider_terms_history"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    provider_id = Column(GUID(), ForeignKey("ai_providers.id"), nullable=False, index=True)
    terms_version = Column(String(100), nullable=True)
    terms_url = Column(String(1024), nullable=True)
    data_retention = Column(Text, nullable=True)
    training_policy = Column(Text, nullable=True)
    commercial_conditions = Column(Text, nullable=True)
    restrictions = Column(JSON, nullable=True)
    effective_date = Column(DateTime, nullable=True)
    verified_at = Column(DateTime, nullable=True)


class ModelBenchmark(Base):
    __tablename__ = "model_benchmarks"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    model_id = Column(GUID(), ForeignKey("ai_models.id"), nullable=False, index=True)
    provider_id = Column(GUID(), ForeignKey("ai_providers.id"), nullable=True)
    benchmark_type = Column(String(100), nullable=False)
    dataset_id = Column(String(200), nullable=True)
    configuration = Column(JSON, nullable=True)
    model_version = Column(String(100), nullable=True)
    environment = Column(JSON, nullable=True)
    result_metrics = Column(JSON, nullable=True)
    raw_result_reference = Column(Text, nullable=True)
    benchmark_status = Column(String(50), default="PENDING")
    executed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class BenchmarkDataset(Base):
    __tablename__ = "benchmark_datasets"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    dataset_name = Column(String(200), nullable=False)
    source_url = Column(String(1024), nullable=True)
    license = Column(String(200), nullable=True)
    version = Column(String(50), nullable=True)
    supported_tasks = Column(JSON, nullable=True)
    checksum = Column(String(128), nullable=True)
    approval_status = Column(String(50), default="PENDING")


class ModelRoutingProfile(Base):
    __tablename__ = "model_routing_profiles"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    profile_name = Column(String(200), nullable=False)
    priority_settings = Column(JSON, nullable=True)
    budget_rules = Column(JSON, nullable=True)
    privacy_rules = Column(JSON, nullable=True)
    fallback_rules = Column(JSON, nullable=True)
    enabled = Column(String(10), default="true")
    created_at = Column(DateTime, default=datetime.utcnow)


class ModelRoutingDecision(Base):
    __tablename__ = "model_routing_decisions"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    task_id = Column(String(200), nullable=True)
    selected_model_id = Column(GUID(), ForeignKey("ai_models.id"), nullable=True)
    selected_provider_id = Column(GUID(), ForeignKey("ai_providers.id"), nullable=True)
    rejected_candidates = Column(JSON, nullable=True)
    decision_reason = Column(Text, nullable=True)
    estimated_cost = Column(Float, nullable=True)
    actual_cost = Column(Float, nullable=True)
    benchmark_evidence = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AIGenerationJob(Base):
    __tablename__ = "ai_generation_jobs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    task_id = Column(String(200), nullable=True)
    model_id = Column(GUID(), ForeignKey("ai_models.id"), nullable=True)
    provider_id = Column(GUID(), ForeignKey("ai_providers.id"), nullable=True)
    provider_job_id = Column(String(200), nullable=True)
    idempotency_key = Column(String(200), nullable=True)
    request_metadata = Column(JSON, nullable=True)
    estimated_cost = Column(Float, nullable=True)
    actual_cost = Column(Float, nullable=True)
    status = Column(String(50), default="CREATED")
    submitted_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ProviderUsageRecord(Base):
    __tablename__ = "provider_usage_records"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    provider_id = Column(GUID(), ForeignKey("ai_providers.id"), nullable=False, index=True)
    model_id = Column(GUID(), ForeignKey("ai_models.id"), nullable=True)
    job_id = Column(GUID(), ForeignKey("ai_generation_jobs.id"), nullable=True)
    input_units = Column(Float, nullable=True)
    output_units = Column(Float, nullable=True)
    generated_duration = Column(Float, nullable=True)
    currency = Column(String(20), default="USD")
    estimated_cost = Column(Float, nullable=True)
    actual_cost = Column(Float, nullable=True)
    recorded_at = Column(DateTime, default=datetime.utcnow)


class ProviderHealthRecord(Base):
    __tablename__ = "provider_health_records"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    provider_id = Column(GUID(), ForeignKey("ai_providers.id"), nullable=False, index=True)
    status = Column(String(50), nullable=False)
    latency = Column(Float, nullable=True)
    error_rate = Column(Float, nullable=True)
    test_type = Column(String(100), nullable=True)
    checked_at = Column(DateTime, default=datetime.utcnow)


class HardwareProfile(Base):
    __tablename__ = "hardware_profiles"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    cpu = Column(String(200), nullable=True)
    ram_total = Column(Float, nullable=True)
    ram_available = Column(Float, nullable=True)
    gpu = Column(String(200), nullable=True)
    vram_total = Column(Float, nullable=True)
    vram_available = Column(Float, nullable=True)
    operating_system = Column(String(100), nullable=True)
    runtime_metadata = Column(JSON, nullable=True)
    detected_at = Column(DateTime, default=datetime.utcnow)


class ModelResourceCompatibility(Base):
    __tablename__ = "model_resource_compatibility"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    model_id = Column(GUID(), ForeignKey("ai_models.id"), nullable=False, index=True)
    hardware_profile_id = Column(GUID(), ForeignKey("hardware_profiles.id"), nullable=False, index=True)
    compatibility_status = Column(String(50), default="NOT_VERIFIED")
    estimated_ram = Column(Float, nullable=True)
    estimated_vram = Column(Float, nullable=True)
    benchmark_result_id = Column(GUID(), ForeignKey("model_benchmarks.id"), nullable=True)
    limitations = Column(Text, nullable=True)
    verified_at = Column(DateTime, nullable=True)


class ModelDiscoveryRecord(Base):
    __tablename__ = "model_discovery_records"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    researcher_run_id = Column(String(200), nullable=True)
    model_id = Column(GUID(), ForeignKey("ai_models.id"), nullable=True)
    source_url = Column(String(1024), nullable=True)
    discovery_date = Column(DateTime, default=datetime.utcnow)
    source_type = Column(String(100), nullable=True)
    evidence = Column(JSON, nullable=True)
    evaluation_status = Column(String(50), default="PENDING")
