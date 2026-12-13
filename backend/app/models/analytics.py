import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Text, JSON
from app.models.base import Base, GUID, new_uuid


class AnalyticsCollectionJob(Base):
    __tablename__ = "analytics_collection_jobs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    publication_job_id = Column(GUID(), ForeignKey("publishing_jobs.id"), nullable=True, index=True)
    platform = Column(String(100), nullable=True)
    source = Column(String(100), default="OFFICIAL_API")
    status = Column(String(50), default="PENDING")
    metrics_imported = Column(Integer, default=0)
    error_details = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AnalyticsMetricObservation(Base):
    __tablename__ = "analytics_metric_observations"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    collection_id = Column(GUID(), ForeignKey("analytics_collection_jobs.id"), nullable=True, index=True)
    publication_job_id = Column(GUID(), ForeignKey("publishing_jobs.id"), nullable=False, index=True)
    platform = Column(String(100), nullable=False, index=True)
    platform_publication_id = Column(String(300), nullable=True)
    asset_id = Column(String(200), nullable=True, index=True)
    metric = Column(String(100), nullable=False, index=True)
    source_metric = Column(String(100), nullable=True)
    value = Column(Float, nullable=False)
    unit = Column(String(50), nullable=True)
    period_start = Column(DateTime, nullable=True)
    period_end = Column(DateTime, nullable=True)
    collected_at = Column(DateTime, default=datetime.utcnow)
    source = Column(String(100), default="MANUAL_IMPORT")
    api_version = Column(String(50), nullable=True)
    data_quality = Column(String(50), default="VERIFIED")
    freshness = Column(String(50), default="CURRENT")
    metric_definition = Column(Text, nullable=True)
    comparability = Column(String(50), default="PLATFORM_SPECIFIC")
    raw_snapshot = Column(JSON, nullable=True)


class ContentPerformanceFeature(Base):
    __tablename__ = "content_performance_features"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    publication_job_id = Column(GUID(), ForeignKey("publishing_jobs.id"), nullable=True, index=True)
    asset_id = Column(String(200), nullable=True)
    platform = Column(String(100), nullable=True)
    topic = Column(String(300), nullable=True)
    language = Column(String(50), nullable=True)
    duration_seconds = Column(Float, nullable=True)
    hook_type = Column(String(100), nullable=True)
    format = Column(String(100), nullable=True)
    published_hour = Column(Integer, nullable=True)
    published_day = Column(String(20), nullable=True)
    features = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class PerformanceBaseline(Base):
    __tablename__ = "performance_baselines"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    platform = Column(String(100), nullable=False)
    metric = Column(String(100), nullable=False)
    baseline_value = Column(Float, nullable=True)
    sample_size = Column(Integer, default=0)
    calculated_at = Column(DateTime, default=datetime.utcnow)


class ContentExperiment(Base):
    __tablename__ = "content_experiments"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(String(200), nullable=True)
    name = Column(String(300), nullable=False)
    hypothesis = Column(Text, nullable=False)
    platform = Column(String(100), nullable=True)
    primary_metric = Column(String(100), nullable=False)
    evaluation_days = Column(Integer, default=7)
    sample_size_target = Column(Integer, default=30)
    status = Column(String(50), default="DRAFT")
    result_summary = Column(JSON, nullable=True)
    created_by = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)


class ExperimentVariant(Base):
    __tablename__ = "experiment_variants"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    experiment_id = Column(GUID(), ForeignKey("content_experiments.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    changes = Column(JSON, nullable=True)
    publication_job_id = Column(GUID(), ForeignKey("publishing_jobs.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ExperimentObservation(Base):
    __tablename__ = "experiment_observations"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    experiment_id = Column(GUID(), ForeignKey("content_experiments.id"), nullable=False, index=True)
    variant_id = Column(GUID(), ForeignKey("experiment_variants.id"), nullable=False)
    metric = Column(String(100), nullable=False)
    value = Column(Float, nullable=False)
    observed_at = Column(DateTime, default=datetime.utcnow)


class ExperimentResult(Base):
    __tablename__ = "experiment_results"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    experiment_id = Column(GUID(), ForeignKey("content_experiments.id"), nullable=False, index=True)
    metric = Column(String(100), nullable=False)
    control_mean = Column(Float, nullable=True)
    treatment_mean = Column(Float, nullable=True)
    difference = Column(Float, nullable=True)
    sample_size = Column(Integer, default=0)
    confidence = Column(String(50), default="INSUFFICIENT_DATA")
    conclusion = Column(Text, nullable=True)
    caveats = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class PerformanceRecommendation(Base):
    __tablename__ = "performance_recommendations"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(String(200), nullable=True)
    recommendation = Column(Text, nullable=False)
    reason = Column(Text, nullable=True)
    metric = Column(String(100), nullable=True)
    platform = Column(String(100), nullable=True)
    evidence = Column(JSON, nullable=True)
    sample_size = Column(Integer, default=0)
    confidence = Column(String(50), default="INSUFFICIENT_DATA")
    status = Column(String(50), default="PROPOSED")
    review_date = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AnalyticsLearningRecord(Base):
    __tablename__ = "analytics_learning_records"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    recommendation_id = Column(GUID(), ForeignKey("performance_recommendations.id"), nullable=True)
    lesson = Column(Text, nullable=False)
    evidence = Column(JSON, nullable=True)
    record_type = Column(String(50), default="STATISTICAL_PATTERN")
    status = Column(String(50), default="PENDING_APPROVAL")
    approved_by = Column(String(200), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AnalyticsForecastRun(Base):
    __tablename__ = "analytics_forecast_runs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    publication_job_id = Column(GUID(), ForeignKey("publishing_jobs.id"), nullable=True)
    metric = Column(String(100), nullable=False)
    model_name = Column(String(100), default="moving_average")
    model_version = Column(String(50), default="1")
    horizon_days = Column(Integer, default=7)
    training_start = Column(DateTime, nullable=True)
    training_end = Column(DateTime, nullable=True)
    sample_size = Column(Integer, default=0)
    status = Column(String(50), default="PENDING")
    evaluation_metric = Column(String(100), default="MAE")
    created_at = Column(DateTime, default=datetime.utcnow)


class AnalyticsForecastPrediction(Base):
    __tablename__ = "analytics_forecast_predictions"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    forecast_run_id = Column(GUID(), ForeignKey("analytics_forecast_runs.id"), nullable=False, index=True)
    predicted_value = Column(Float, nullable=True)
    lower_bound = Column(Float, nullable=True)
    upper_bound = Column(Float, nullable=True)
    confidence = Column(String(50), default="LOW")
    limitations = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AnalyticsReport(Base):
    __tablename__ = "analytics_reports"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    report_type = Column(String(50), nullable=False)
    period_start = Column(DateTime, nullable=True)
    period_end = Column(DateTime, nullable=True)
    content = Column(JSON, nullable=True)
    created_by = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AnalyticsAlert(Base):
    __tablename__ = "analytics_alerts"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    publication_job_id = Column(GUID(), ForeignKey("publishing_jobs.id"), nullable=True)
    metric = Column(String(100), nullable=True)
    alert_type = Column(String(100), nullable=False)
    observed_value = Column(Float, nullable=True)
    baseline_value = Column(Float, nullable=True)
    deviation = Column(Float, nullable=True)
    explanation = Column(Text, nullable=True)
    status = Column(String(50), default="OPEN")
    created_at = Column(DateTime, default=datetime.utcnow)


class AnalyticsAuditEvent(Base):
    __tablename__ = "analytics_audit_events"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    event_type = Column(String(100), nullable=False)
    actor_id = Column(String(200), nullable=True)
    detail = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
