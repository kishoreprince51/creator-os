import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Text, JSON
from app.models.base import Base, GUID


class EditingProject(Base):
    __tablename__ = "editing_projects"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    creative_project_id = Column(GUID(), ForeignKey("creative_projects.id"), nullable=True)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String(300), nullable=False)
    status = Column(String(50), default="DRAFT")
    active_timeline_version = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Timeline(Base):
    __tablename__ = "timelines"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    editing_project_id = Column(GUID(), ForeignKey("editing_projects.id"), nullable=False, index=True)
    version = Column(Integer, default=1)
    frame_rate_numerator = Column(Integer, default=30)
    frame_rate_denominator = Column(Integer, default=1)
    resolution_width = Column(Integer, default=1920)
    resolution_height = Column(Integer, default=1080)
    duration = Column(Float, default=0)
    timeline_data = Column(JSON, nullable=True)
    created_by = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class TimelineTrack(Base):
    __tablename__ = "timeline_tracks"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    timeline_id = Column(GUID(), ForeignKey("timelines.id"), nullable=False, index=True)
    track_type = Column(String(50), nullable=False)
    track_name = Column(String(200), nullable=True)
    track_order = Column(Integer, default=0)
    muted = Column(String(10), default="false")
    locked = Column(String(10), default="false")
    visible = Column(String(10), default="true")
    settings = Column(JSON, nullable=True)


class TimelineClip(Base):
    __tablename__ = "timeline_clips"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    track_id = Column(GUID(), ForeignKey("timeline_tracks.id"), nullable=False, index=True)
    asset_id = Column(String(200), nullable=True)
    timeline_start = Column(Float, default=0)
    source_start = Column(Float, default=0)
    source_end = Column(Float, nullable=True)
    duration = Column(Float, nullable=True)
    playback_speed = Column(Float, default=1)
    clip_settings = Column(JSON, nullable=True)


class TimelineTransition(Base):
    __tablename__ = "timeline_transitions"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    timeline_id = Column(GUID(), ForeignKey("timelines.id"), nullable=False, index=True)
    source_clip_id = Column(String(200), nullable=True)
    destination_clip_id = Column(String(200), nullable=True)
    transition_type = Column(String(50), default="cut")
    duration = Column(Float, default=0)
    parameters = Column(JSON, nullable=True)


class TimelineTextOverlay(Base):
    __tablename__ = "timeline_text_overlays"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    timeline_id = Column(GUID(), ForeignKey("timelines.id"), nullable=False, index=True)
    text_content = Column(Text, nullable=True)
    start_time = Column(Float, default=0)
    end_time = Column(Float, default=0)
    style = Column(JSON, nullable=True)
    animation_settings = Column(JSON, nullable=True)


class TimelineSubtitle(Base):
    __tablename__ = "timeline_subtitles"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    timeline_id = Column(GUID(), ForeignKey("timelines.id"), nullable=False, index=True)
    language = Column(String(50), default="en")
    subtitle_format = Column(String(20), default="srt")
    subtitle_content = Column(Text, nullable=True)
    style_settings = Column(JSON, nullable=True)
    version = Column(Integer, default=1)


class TimelineAudioSettings(Base):
    __tablename__ = "timeline_audio_settings"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    timeline_id = Column(GUID(), ForeignKey("timelines.id"), nullable=False, index=True)
    track_id = Column(String(200), nullable=True)
    volume = Column(Float, default=1.0)
    fade_in = Column(Float, default=0)
    fade_out = Column(Float, default=0)
    ducking_settings = Column(JSON, nullable=True)
    normalization_settings = Column(JSON, nullable=True)


class RenderJob(Base):
    __tablename__ = "render_jobs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    editing_project_id = Column(GUID(), ForeignKey("editing_projects.id"), nullable=False, index=True)
    timeline_id = Column(GUID(), ForeignKey("timelines.id"), nullable=False)
    timeline_version = Column(Integer, default=1)
    export_preset_id = Column(String(200), nullable=True)
    status = Column(String(50), default="QUEUED", index=True)
    progress = Column(Float, default=0)
    output_asset_id = Column(String(200), nullable=True)
    error_details = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class RenderPreset(Base):
    __tablename__ = "render_presets"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    preset_name = Column(String(200), nullable=False)
    preset_data = Column(JSON, nullable=True)
    platform_target = Column(String(100), nullable=True)
    is_default = Column(String(10), default="false")


class RenderOutput(Base):
    __tablename__ = "render_outputs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    render_job_id = Column(GUID(), ForeignKey("render_jobs.id"), nullable=False, index=True)
    storage_key = Column(String(1024), nullable=True)
    checksum = Column(String(128), nullable=True)
    file_size = Column(Integer, nullable=True)
    duration = Column(Float, nullable=True)
    metadata_json = Column(JSON, nullable=True)
    qa_status = Column(String(50), default="NOT_CHECKED")


class RenderQAReport(Base):
    __tablename__ = "render_qa_reports"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    render_output_id = Column(GUID(), ForeignKey("render_outputs.id"), nullable=False, index=True)
    check_type = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False)
    findings = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class EditingHistory(Base):
    __tablename__ = "editing_history"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    editing_project_id = Column(GUID(), ForeignKey("editing_projects.id"), nullable=False, index=True)
    timeline_version = Column(Integer, nullable=True)
    change_summary = Column(Text, nullable=True)
    changed_by = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
