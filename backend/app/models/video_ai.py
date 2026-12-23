import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Text, JSON
from app.models.base import Base, GUID


class CharacterBible(Base):
    __tablename__ = "character_bibles"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    reference_images = Column(JSON, nullable=True)
    face_description = Column(Text, nullable=True)
    hair = Column(String(300), nullable=True)
    clothing = Column(Text, nullable=True)
    body_description = Column(Text, nullable=True)
    voice_profile = Column(String(200), nullable=True)
    visual_style = Column(String(200), nullable=True)
    identity_references = Column(JSON, nullable=True)
    scene_appearances = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class SceneBible(Base):
    __tablename__ = "scene_bibles"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    environment_description = Column(Text, nullable=True)
    architecture = Column(Text, nullable=True)
    objects = Column(JSON, nullable=True)
    lighting = Column(String(300), nullable=True)
    color_palette = Column(JSON, nullable=True)
    spatial_layout = Column(Text, nullable=True)
    camera_position = Column(String(300), nullable=True)
    reference_images = Column(JSON, nullable=True)
    continuity_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class DirectorProject(Base):
    __tablename__ = "director_projects"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    title = Column(String(300), nullable=False)
    topic = Column(Text, nullable=True)
    video_format = Column(String(80), default="youtube_landscape")
    status = Column(String(50), default="CREATED")
    script = Column(Text, nullable=True)
    storyboard = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class VideoShot(Base):
    __tablename__ = "video_shots"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    project_id = Column(GUID(), ForeignKey("director_projects.id"), nullable=False, index=True)
    scene_number = Column(Integer, nullable=False)
    description = Column(Text, nullable=True)
    prompt = Column(Text, nullable=True)
    negative_prompt = Column(Text, nullable=True)
    camera = Column(String(200), nullable=True)
    motion = Column(String(200), nullable=True)
    duration = Column(Float, default=5.0)
    character_ids = Column(JSON, nullable=True)
    scene_id = Column(GUID(), ForeignKey("scene_bibles.id"), nullable=True)
    status = Column(String(50), default="CREATED")
    created_at = Column(DateTime, default=datetime.utcnow)


class VideoEngineJob(Base):
    __tablename__ = "video_engine_jobs"
    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(GUID(), ForeignKey("director_projects.id"), nullable=True, index=True)
    shot_id = Column(GUID(), ForeignKey("video_shots.id"), nullable=True, index=True)
    engine = Column(String(80), nullable=False)
    status = Column(String(50), default="CREATED")
    progress = Column(Integer, default=0)
    prompt = Column(Text, nullable=True)
    parameters = Column(JSON, nullable=True)
    error = Column(Text, nullable=True)
    output_path = Column(String(1024), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
