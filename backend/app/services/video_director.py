"""AI Director orchestration and production workflow.

The director coordinates script, storyboard, character, scene, camera, motion,
generation, quality, and editing stages. Generation is fail-closed when an
engine is unavailable. No fake success or progress is written.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.base import new_uuid
from app.models import (
    CharacterBible, SceneBible, DirectorProject, VideoShot, VideoEngineJob,
    EditingProject, Timeline, MediaAsset, GeneratedAsset,
)
from app.services import video_engines
from app.services import editor as editor_service
from app.services.media_storage import storage_root
from app.services.hardware import detect_all
from app.services.safety import analyze_text

FORMAT_SETTINGS = {
    "youtube_landscape": {"aspect": "16:9", "width": 1920, "height": 1080, "duration": 60},
    "youtube_shorts": {"aspect": "9:16", "width": 1080, "height": 1920, "duration": 45},
    "instagram_reels": {"aspect": "9:16", "width": 1080, "height": 1920, "duration": 30},
    "tiktok_vertical": {"aspect": "9:16", "width": 1080, "height": 1920, "duration": 30},
    "documentary": {"aspect": "16:9", "width": 1920, "height": 1080, "duration": 120},
    "educational": {"aspect": "16:9", "width": 1920, "height": 1080, "duration": 90},
    "cinematic": {"aspect": "16:9", "width": 1920, "height": 1080, "duration": 90},
    "faceless": {"aspect": "9:16", "width": 1080, "height": 1920, "duration": 45},
    "marketing": {"aspect": "16:9", "width": 1920, "height": 1080, "duration": 45},
}


def create_character(db: Session, workspace_id: str, data: Dict[str, Any]) -> CharacterBible:
    c = CharacterBible(
        id=new_uuid(), workspace_id=workspace_id, name=data["name"],
        reference_images=data.get("reference_images") or [],
        face_description=data.get("face_description"), hair=data.get("hair"),
        clothing=data.get("clothing"), body_description=data.get("body_description"),
        voice_profile=data.get("voice_profile"), visual_style=data.get("visual_style"),
        identity_references=data.get("identity_references") or [],
        scene_appearances=data.get("scene_appearances") or [],
    )
    db.add(c); db.commit(); db.refresh(c)
    return c


def list_characters(db: Session, workspace_id: str) -> List[CharacterBible]:
    return db.query(CharacterBible).filter(CharacterBible.workspace_id == workspace_id).order_by(CharacterBible.created_at.desc()).all()


def create_scene(db: Session, workspace_id: str, data: Dict[str, Any]) -> SceneBible:
    s = SceneBible(
        id=new_uuid(), workspace_id=workspace_id, name=data["name"],
        environment_description=data.get("environment_description"),
        architecture=data.get("architecture"), objects=data.get("objects") or [],
        lighting=data.get("lighting"), color_palette=data.get("color_palette") or [],
        spatial_layout=data.get("spatial_layout"), camera_position=data.get("camera_position"),
        reference_images=data.get("reference_images") or [],
        continuity_notes=data.get("continuity_notes"),
    )
    db.add(s); db.commit(); db.refresh(s)
    return s


def list_scenes(db: Session, workspace_id: str) -> List[SceneBible]:
    return db.query(SceneBible).filter(SceneBible.workspace_id == workspace_id).order_by(SceneBible.created_at.desc()).all()


def create_project(db: Session, workspace_id: str, data: Dict[str, Any]) -> DirectorProject:
    p = DirectorProject(
        id=new_uuid(), workspace_id=workspace_id, title=data["title"],
        topic=data.get("topic"), video_format=data.get("video_format", "youtube_landscape"),
        status="CREATED",
    )
    db.add(p); db.commit(); db.refresh(p)
    return p


def list_projects(db: Session, workspace_id: str) -> List[DirectorProject]:
    return db.query(DirectorProject).filter(DirectorProject.workspace_id == workspace_id).order_by(DirectorProject.created_at.desc()).all()


def generate_script(db: Session, project: DirectorProject) -> str:
    topic = (project.topic or project.title or "").strip()
    settings = FORMAT_SETTINGS.get(project.video_format, FORMAT_SETTINGS["youtube_landscape"])
    target = settings["duration"]
    script = (
        f"Title: {project.title}\n\n"
        f"Hook: A clear opening about {topic}.\n"
        f"Scene 1: Introduce {topic} and why it matters.\n"
        f"Scene 2: Show the main idea with a concrete example.\n"
        f"Scene 3: Explain the key steps or evidence.\n"
        f"Scene 4: Show the result or lesson.\n"
        f"Scene 5: Close with a call to action.\n\n"
        f"Format: {project.video_format} ({settings['aspect']}, target {target}s)."
    )
    project.script = script
    project.status = "SCRIPT_READY"
    db.commit()
    return script


def generate_storyboard(db: Session, project: DirectorProject, shot_count: int = 5) -> List[VideoShot]:
    if not project.script:
        generate_script(db, project)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", project.script or "") if s.strip()]
    lines = [s for s in sentences if not s.startswith("Title:") and not s.startswith("Format:")]
    if not lines:
        lines = [project.topic or project.title]
    shots: List[VideoShot] = []
    for i, line in enumerate(lines[:shot_count], start=1):
        shot = VideoShot(
            id=new_uuid(), project_id=project.id, scene_number=i,
            description=line, prompt=f"{project.title}: {line}",
            negative_prompt="blurry, low quality, watermark, distorted face",
            camera="slow push-in" if i % 2 else "wide establishing shot",
            motion="gentle camera movement",
            duration=max(3.0, round(FORMAT_SETTINGS.get(project.video_format, {}).get("duration", 60) / max(1, min(len(lines), shot_count)), 2)),
            character_ids=[], scene_id=None, status="READY",
        )
        db.add(shot); shots.append(shot)
    project.storyboard = [{"scene_number": s.scene_number, "description": s.description,
                           "prompt": s.prompt, "camera": s.camera, "motion": s.motion,
                           "duration": s.duration} for s in shots]
    project.status = "STORYBOARD_READY"
    db.commit()
    for s in shots:
        db.refresh(s)
    return shots


def list_shots(db: Session, project_id: str) -> List[VideoShot]:
    return db.query(VideoShot).filter(VideoShot.project_id == project_id).order_by(VideoShot.scene_number).all()


def _context_for_shot(db: Session, shot: VideoShot) -> Dict[str, Any]:
    chars = []
    for cid in shot.character_ids or []:
        c = db.query(CharacterBible).filter(CharacterBible.id == cid).first()
        if c:
            chars.append({"id": str(c.id), "name": c.name, "face": c.face_description,
                          "hair": c.hair, "clothing": c.clothing, "body": c.body_description,
                          "style": c.visual_style, "references": c.reference_images or []})
    scene = None
    if shot.scene_id:
        sc = db.query(SceneBible).filter(SceneBible.id == shot.scene_id).first()
        if sc:
            scene = {"id": str(sc.id), "name": sc.name, "environment": sc.environment_description,
                     "lighting": sc.lighting, "palette": sc.color_palette,
                     "layout": sc.spatial_layout, "camera": sc.camera_position,
                     "references": sc.reference_images or [], "continuity": sc.continuity_notes}
    return {"characters": chars, "scene": scene}


def generate_shot(db: Session, workspace_id: str, shot: VideoShot, prefer_engine: Optional[str] = None) -> VideoEngineJob:
    findings = analyze_text(shot.prompt or "")
    hard = [f for f in findings if f.get("severity") == "HIGH"]
    capability = "character_consistent_text_to_video" if shot.character_ids else "text_to_video"
    engine = video_engines.select_engine(capability, prefer_engine)
    engine_name = engine.name if engine else "none"
    job = VideoEngineJob(id=new_uuid(), workspace_id=workspace_id, project_id=shot.project_id,
                         shot_id=shot.id, engine=engine_name, status="CREATED",
                         prompt=shot.prompt, parameters={"camera": shot.camera, "motion": shot.motion,
                                                         "duration": shot.duration,
                                                         "context": _context_for_shot(db, shot)})
    db.add(job); db.commit(); db.refresh(job)
    if hard:
        job.status = "BLOCKED"; job.error = "Safety policy blocked this prompt."; job.completed_at = datetime.utcnow()
        shot.status = "BLOCKED"; db.commit(); return job
    if not engine:
        job.status = "BLOCKED"; job.error = "No compatible video engine is registered."
        job.completed_at = datetime.utcnow(); shot.status = "BLOCKED"; db.commit(); return job
    result = engine.generate(shot.prompt or "", job.parameters or {})
    status = result.get("status", "FAILED")
    job.status = status
    if status == "COMPLETED":
        response = result.get("response") or {}
        job.output_path = response.get("output_path") or response.get("video_path")
        job.progress = 100
        shot.status = "GENERATED"
    else:
        job.error = result.get("error") or f"Engine returned {status}"
        shot.status = "BLOCKED" if status.startswith("BLOCKED") else "FAILED"
    job.completed_at = datetime.utcnow()
    db.commit()
    return job


def generate_project(db: Session, workspace_id: str, project: DirectorProject, prefer_engine: Optional[str] = None) -> List[VideoEngineJob]:
    shots = list_shots(db, str(project.id))
    if not shots:
        shots = generate_storyboard(db, project)
    jobs = []
    for shot in shots:
        jobs.append(generate_shot(db, workspace_id, shot, prefer_engine))
    project.status = "GENERATION_BLOCKED" if all(j.status.startswith("BLOCKED") for j in jobs) else "GENERATION_RUN"
    db.commit()
    return jobs


def regenerate_shot(db: Session, workspace_id: str, shot_id: str, prefer_engine: Optional[str] = None) -> Optional[VideoEngineJob]:
    shot = db.query(VideoShot).filter(VideoShot.id == shot_id).first()
    if not shot:
        return None
    return generate_shot(db, workspace_id, shot, prefer_engine)


def build_timeline(db: Session, workspace_id: str, project: DirectorProject) -> Dict[str, Any]:
    settings = FORMAT_SETTINGS.get(project.video_format, FORMAT_SETTINGS["youtube_landscape"])
    ep = EditingProject(id=new_uuid(), workspace_id=workspace_id, name=project.title, status="DRAFT")
    db.add(ep); db.commit(); db.refresh(ep)
    tl = editor_service.create_timeline(db, ep, width=settings["width"], height=settings["height"], fps=30)
    tl.timeline_data = {"tracks": [
        {"id": str(new_uuid()), "type": "video", "name": "Video", "clips": [], "muted": False, "locked": False, "visible": True},
        {"id": str(new_uuid()), "type": "audio", "name": "Voice", "clips": [], "muted": False, "locked": False, "visible": True},
        {"id": str(new_uuid()), "type": "audio", "name": "Music", "clips": [], "muted": False, "locked": False, "visible": True},
    ], "transitions": [], "overlays": [], "subtitles": [], "audio_settings": []}
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(tl, "timeline_data")
    cursor = 0.0
    missing = []
    for shot in list_shots(db, str(project.id)):
        job = db.query(VideoEngineJob).filter(VideoEngineJob.shot_id == shot.id, VideoEngineJob.status == "COMPLETED").order_by(VideoEngineJob.created_at.desc()).first()
        if not job or not job.output_path:
            missing.append(shot.scene_number)
            cursor += shot.duration or 5.0
            continue
        root = storage_root()
        path = root / job.output_path
        if not path.exists():
            missing.append(shot.scene_number)
            cursor += shot.duration or 5.0
            continue
        duration = shot.duration or 5.0
        clip = {"id": str(new_uuid()), "asset_id": job.output_path, "timeline_start": cursor,
                "source_start": 0, "duration": duration, "speed": 1}
        for t in tl.timeline_data["tracks"]:
            if t["type"] == "video":
                t["clips"].append(clip)
                break
        cursor += duration
    tl.duration = cursor
    flag_modified(tl, "timeline_data")
    project.status = "TIMELINE_READY" if not missing else "TIMELINE_INCOMPLETE"
    db.commit()
    return {"editing_project_id": str(ep.id), "timeline_id": str(tl.id), "duration": cursor,
            "missing_shots": missing, "status": project.status,
            "aspect_ratio": settings["aspect"], "resolution": f"{settings['width']}x{settings['height']}"}


def render_project(db: Session, workspace_id: str, project: DirectorProject, timeline_id: str):
    ep = db.query(EditingProject).filter(EditingProject.workspace_id == workspace_id, EditingProject.name == project.title).order_by(EditingProject.created_at.desc()).first()
    tl = db.query(Timeline).filter(Timeline.id == timeline_id).first()
    if not ep or not tl:
        return None
    return editor_service.render_timeline(db, ep, tl, preset=project.video_format)


def director_status() -> Dict[str, Any]:
    return {
        "hardware": detect_all(),
        "engines": video_engines.list_engines(),
        "agents": [
            {"name": "Director Agent", "role": "coordinates production and approvals"},
            {"name": "Script Agent", "role": "writes scripts"},
            {"name": "Storyboard Agent", "role": "creates shot sequence"},
            {"name": "Character Agent", "role": "retrieves character bible"},
            {"name": "Scene Agent", "role": "retrieves scene bible"},
            {"name": "Camera Agent", "role": "creates camera instructions"},
            {"name": "Motion Agent", "role": "defines movement"},
            {"name": "Video Generation Agent", "role": "routes and runs engines"},
            {"name": "Voice Agent", "role": "creates narration"},
            {"name": "Audio Agent", "role": "adds music and effects"},
            {"name": "Editing Agent", "role": "assembles timeline"},
            {"name": "Quality Agent", "role": "inspects output"},
            {"name": "Render Agent", "role": "exports final video"},
        ],
    }
