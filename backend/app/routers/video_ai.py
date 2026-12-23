from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Any, Dict, List, Optional

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.models import CharacterBible, SceneBible, DirectorProject, VideoShot, VideoEngineJob
from app.services import video_engines, provider_manager
from app.services.hardware import detect_all
from app.services.video_director import (
    create_character, list_characters, create_scene, list_scenes, create_project,
    list_projects, generate_script, generate_storyboard, list_shots, generate_project,
    regenerate_shot, build_timeline, render_project, director_status,
)

router = APIRouter(prefix="/video-ai", tags=["video-ai"])


class CharacterCreate(BaseModel):
    name: str
    reference_images: Optional[List[str]] = None
    face_description: Optional[str] = None
    hair: Optional[str] = None
    clothing: Optional[str] = None
    body_description: Optional[str] = None
    voice_profile: Optional[str] = None
    visual_style: Optional[str] = None
    identity_references: Optional[List[str]] = None
    scene_appearances: Optional[List[str]] = None


class SceneCreate(BaseModel):
    name: str
    environment_description: Optional[str] = None
    architecture: Optional[str] = None
    objects: Optional[List[str]] = None
    lighting: Optional[str] = None
    color_palette: Optional[List[str]] = None
    spatial_layout: Optional[str] = None
    camera_position: Optional[str] = None
    reference_images: Optional[List[str]] = None
    continuity_notes: Optional[str] = None


class ProjectCreate(BaseModel):
    title: str
    topic: Optional[str] = None
    video_format: str = "youtube_landscape"


class GenerateRequest(BaseModel):
    engine: Optional[str] = None


class ShotContextRequest(BaseModel):
    character_ids: Optional[List[str]] = None
    scene_id: Optional[str] = None
    camera: Optional[str] = None
    motion: Optional[str] = None
    prompt: Optional[str] = None
    negative_prompt: Optional[str] = None
    duration: Optional[float] = None


class RenderRequest(BaseModel):
    timeline_id: str


@router.get("/status")
def status():
    return director_status()


@router.get("/hardware")
def hardware():
    return detect_all()


@router.get("/engines")
def engines():
    return video_engines.list_engines()


@router.get("/providers")
def providers(units: float = 0, unit_cost: Optional[float] = None):
    return {"providers": provider_manager.list_providers(),
            "fallback": provider_manager.fallback_available(),
            "estimate": provider_manager.estimate_cost("local_ffmpeg", units, unit_cost)}


@router.post("/characters")
def character_create(body: CharacterCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    c = create_character(db, workspace_id, body.model_dump())
    return {"id": str(c.id), "name": c.name}


@router.get("/characters")
def character_list(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return [{"id": str(c.id), "name": c.name, "reference_images": c.reference_images,
             "face_description": c.face_description, "hair": c.hair, "clothing": c.clothing,
             "body_description": c.body_description, "voice_profile": c.voice_profile,
             "visual_style": c.visual_style, "identity_references": c.identity_references,
             "scene_appearances": c.scene_appearances} for c in list_characters(db, workspace_id)]


@router.post("/scenes")
def scene_create(body: SceneCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    s = create_scene(db, workspace_id, body.model_dump())
    return {"id": str(s.id), "name": s.name}


@router.get("/scenes")
def scene_list(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return [{"id": str(s.id), "name": s.name, "environment_description": s.environment_description,
             "architecture": s.architecture, "objects": s.objects, "lighting": s.lighting,
             "color_palette": s.color_palette, "spatial_layout": s.spatial_layout,
             "camera_position": s.camera_position, "reference_images": s.reference_images,
             "continuity_notes": s.continuity_notes} for s in list_scenes(db, workspace_id)]


@router.post("/projects")
def project_create(body: ProjectCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = create_project(db, workspace_id, body.model_dump())
    return {"id": str(p.id), "title": p.title, "status": p.status, "video_format": p.video_format}


@router.get("/projects")
def project_list(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return [{"id": str(p.id), "title": p.title, "topic": p.topic, "video_format": p.video_format,
             "status": p.status, "has_script": bool(p.script), "storyboard": p.storyboard} for p in list_projects(db, workspace_id)]


@router.get("/projects/{pid}")
def project_get(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    p = db.query(DirectorProject).filter(DirectorProject.id == pid, DirectorProject.workspace_id == workspace_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(p.id), "title": p.title, "topic": p.topic, "video_format": p.video_format,
            "status": p.status, "script": p.script, "storyboard": p.storyboard,
            "shots": [{"id": str(s.id), "number": s.scene_number, "description": s.description,
                       "prompt": s.prompt, "camera": s.camera, "motion": s.motion,
                       "duration": s.duration, "status": s.status,
                       "character_ids": s.character_ids, "scene_id": str(s.scene_id) if s.scene_id else None}
                      for s in list_shots(db, str(p.id))]}


@router.post("/projects/{pid}/script")
def project_script(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = db.query(DirectorProject).filter(DirectorProject.id == pid, DirectorProject.workspace_id == workspace_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="not found")
    script = generate_script(db, p)
    return {"id": str(p.id), "status": p.status, "script": script}


@router.post("/projects/{pid}/storyboard")
def project_storyboard(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = db.query(DirectorProject).filter(DirectorProject.id == pid, DirectorProject.workspace_id == workspace_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="not found")
    shots = generate_storyboard(db, p)
    return {"id": str(p.id), "status": p.status,
            "shots": [{"id": str(s.id), "number": s.scene_number, "description": s.description,
                       "prompt": s.prompt, "camera": s.camera, "motion": s.motion, "duration": s.duration} for s in shots]}


@router.patch("/shots/{sid}/context")
def shot_context(sid: str, body: ShotContextRequest, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    s = db.query(VideoShot).filter(VideoShot.id == sid).first()
    if not s:
        raise HTTPException(status_code=404, detail="not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(s, field, value)
    db.commit()
    return {"ok": True, "id": str(s.id)}


@router.post("/projects/{pid}/generate")
def project_generate(pid: str, body: GenerateRequest = GenerateRequest(), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = db.query(DirectorProject).filter(DirectorProject.id == pid, DirectorProject.workspace_id == workspace_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="not found")
    jobs = generate_project(db, workspace_id, p, body.engine)
    return {"project_id": str(p.id), "status": p.status,
            "jobs": [{"id": str(j.id), "shot_id": str(j.shot_id) if j.shot_id else None,
                      "engine": j.engine, "status": j.status, "error": j.error,
                      "progress": j.progress} for j in jobs]}


@router.post("/shots/{sid}/regenerate")
def shot_regenerate(sid: str, body: GenerateRequest = GenerateRequest(), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    job = regenerate_shot(db, workspace_id, sid, body.engine)
    if not job:
        raise HTTPException(status_code=404, detail="not found")
    return {"job_id": str(job.id), "engine": job.engine, "status": job.status, "error": job.error}


@router.get("/jobs/{jid}")
def job_get(jid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    j = db.query(VideoEngineJob).filter(VideoEngineJob.id == jid, VideoEngineJob.workspace_id == workspace_id).first()
    if not j:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(j.id), "engine": j.engine, "status": j.status, "progress": j.progress,
            "error": j.error, "output_path": j.output_path, "parameters": j.parameters}


@router.post("/projects/{pid}/timeline")
def project_timeline(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = db.query(DirectorProject).filter(DirectorProject.id == pid, DirectorProject.workspace_id == workspace_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="not found")
    return build_timeline(db, workspace_id, p)


@router.post("/projects/{pid}/render")
def project_render(pid: str, body: RenderRequest, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = db.query(DirectorProject).filter(DirectorProject.id == pid, DirectorProject.workspace_id == workspace_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="not found")
    job = render_project(db, workspace_id, p, body.timeline_id)
    if not job:
        raise HTTPException(status_code=404, detail="timeline not found")
    return {"job_id": str(job.id), "status": job.status, "error": job.error_details,
            "output_asset_id": str(job.output_asset_id) if job.output_asset_id else None}
