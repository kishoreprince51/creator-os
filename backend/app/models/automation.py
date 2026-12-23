"""Models for autonomous content production and auto-publishing."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, Integer, Float, Boolean, DateTime, ForeignKey, JSON
from app.models.base import Base, GUID


class AutomationPolicy(Base):
    __tablename__ = "automation_policies"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), default="Default autonomous policy")
    is_active = Column(Boolean, default=True)
    auto_publish_enabled = Column(Boolean, default=False)
    paused = Column(Boolean, default=False)
    publishing_paused = Column(Boolean, default=False)
    pause_reason = Column(String(500), nullable=True)
    allowed_topics = Column(JSON, default=list)
    prohibited_topics = Column(JSON, default=list)
    platforms = Column(JSON, default=list)
    publishing_schedule = Column(JSON, default=dict)
    content_formats = Column(JSON, default=list)
    quality_thresholds = Column(JSON, default=dict)
    generation_providers = Column(JSON, default=dict)
    research_sources = Column(JSON, default=list)
    spending_limit = Column(Float, default=0.0)
    currency = Column(String(10), default="INR")
    max_concurrent_cycles = Column(Integer, default=1)
    repeat_cooldown_cycles = Column(Integer, default=3)
    manual_review_triggers = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)
    last_cycle_at = Column(DateTime, nullable=True)


class AutomationCycle(Base):
    __tablename__ = "automation_cycles"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    policy_id = Column(GUID(), ForeignKey("automation_policies.id", ondelete="SET NULL"), nullable=True)
    pipeline_type = Column(String(50), default="faceless")
    status = Column(String(50), default="RUNNING", index=True)
    current_stage = Column(String(80), nullable=True)
    topic = Column(String(500), nullable=True)
    title = Column(String(500), nullable=True)
    script = Column(Text, nullable=True)
    storyboard = Column(JSON, default=list)
    stages = Column(JSON, default=list)
    artifacts = Column(JSON, default=list)
    validation = Column(JSON, default=dict)
    decision = Column(String(20), nullable=True)
    publish_results = Column(JSON, default=list)
    analytics = Column(JSON, default=dict)
    cost_estimate = Column(Float, default=0.0)
    actual_cost = Column(Float, default=0.0)
    report_id = Column(GUID(), nullable=True)
    error = Column(Text, nullable=True)
    triggered_by = Column(String(100), default="scheduler")
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)


class MemoryRecord(Base):
    __tablename__ = "memory_records"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    memory_type = Column(String(60), nullable=False, index=True)
    key = Column(String(200), nullable=False)
    content = Column(Text, nullable=True)
    content_json = Column(JSON, default=dict)
    provenance = Column(String(300), nullable=True)
    source_id = Column(String(100), nullable=True)
    confidence = Column(Float, nullable=True)
    checksum = Column(String(128), nullable=False, index=True)
    active = Column(Boolean, default=True)
    deleted = Column(Boolean, default=False)
    deleted_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    last_verified_at = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)


class BossReport(Base):
    __tablename__ = "boss_reports"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    cycle_id = Column(GUID(), nullable=True, index=True)
    period_start = Column(DateTime, nullable=True)
    period_end = Column(DateTime, nullable=True)
    report_json = Column(JSON, default=dict)
    summary = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ContentCalendarEntry(Base):
    __tablename__ = "content_calendar_entries"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    cycle_id = Column(GUID(), nullable=True, index=True)
    topic = Column(String(500), nullable=False)
    platform = Column(String(100), nullable=True)
    format = Column(String(100), nullable=True)
    priority = Column(Integer, default=5)
    status = Column(String(50), default="PLANNED")
    scheduled_for = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AutomationSchedule(Base):
    __tablename__ = "automation_schedules"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    policy_id = Column(GUID(), ForeignKey("automation_policies.id", ondelete="CASCADE"), nullable=False)
    interval_minutes = Column(Integer, default=1440)
    enabled = Column(Boolean, default=True)
    last_run_at = Column(DateTime, nullable=True)
    next_run_at = Column(DateTime, nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
