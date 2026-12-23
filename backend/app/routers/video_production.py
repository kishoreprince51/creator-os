"""Video Production router for Creator OS.

Exposes FFmpeg Skill adapter, OpenMontage adapter, media probe,
render job, artifact, and verification services.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Any, Dict, List, Optional

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.services.ffmpeg_skill_adapter import ffmpeg_skill
from app.services.openmontage_adapter import openmontage_adapter
from app.services.media_probe_service import media_probe_service
from app.services.render_job_service import render_job_service
from app.services.media_artifact_service import media_artifact_service
from app.services.render_verification_service import render_verification_service
from app.services.scene_detection_service import scene_detection_service
from app.services.speech_adapter import speech_adapter
from app.services import timeline_otio
from app.services.comfyui_provider import comfyui_provider
from app.services.production_pipeline import production_pipeline_service

router = APIRouter(prefix="/video-production", tags=["video-production"])


# --- FFmpeg Skill endpoints ---

class ProbeRequest(BaseModel):
    path: str

class CutRequest(BaseModel):
    input_path: str
    output_path: str
    start: float = 0
    duration: Optional[float] = None
    end: Optional[float] = None
    segments: Optional[List[Dict[str, float]]] = None

class JoinRequest(BaseModel):
    input_paths: List[str]
    output_path: str
    transition: Optional[str] = None
    transition_duration: float = 0.5

class ReframeRequest(BaseModel):
    input_path: str
    output_path: str
    aspect: str = "9:16"

class FitRequest(BaseModel):
    input_path: str
    output_path: str
    width: Optional[int] = None
    height: Optional[int] = None
    aspect: Optional[str] = None
    duration: Optional[float] = None
    method: str = "pad"

class CaptionRequest(BaseModel):
    input_path: str
    output_path: str
    subtitle_path: Optional[str] = None
    text: Optional[str] = None
    font_size: int = 24
    position: str = "bottom"

class SilenceRequest(BaseModel):
    input_path: str
    output_path: str
    threshold_db: float = -30
    min_silence_duration: float = 0.5

class MixAudioRequest(BaseModel):
    inputs: List[Dict[str, Any]]
    output_path: str

class NormalizeRequest(BaseModel):
    input_path: str
    output_path: str
    target_lufs: float = -14.0

class SyncRequest(BaseModel):
    video_path: str
    audio_path: str
    output_path: str
    offset: float = 0.0

class OverlayRequest(BaseModel):
    base_path: str
    overlay_path: str
    output_path: str
    position: str = "top-right"
    opacity: float = 1.0

class ColorRequest(BaseModel):
    input_path: str
    output_path: str
    brightness: float = 0.0
    contrast: float = 1.0
    saturation: float = 1.0
    hue: float = 0.0
    lut_path: Optional[str] = None

class RenderRequest(BaseModel):
    input_path: str
    output_path: str
    preset: str = "default"
    width: Optional[int] = None
    height: Optional[int] = None
    fps: Optional[int] = None
    video_bitrate: Optional[str] = None
    audio_bitrate: str = "128k"

class VerifyRequest(BaseModel):
    output_path: str

class WorkflowRequest(BaseModel):
    input_path: str
    operations: List[Dict[str, Any]]
    output_path: str


@router.post("/probe")
def probe(body: ProbeRequest):
    return ffmpeg_skill.probe(body.path)


@router.post("/cut")
def cut(body: CutRequest, current_user=Depends(require_boss)):
    return ffmpeg_skill.cut(body.input_path, body.output_path, body.start, body.duration, body.end, body.segments)


@router.post("/join")
def join(body: JoinRequest, current_user=Depends(require_boss)):
    return ffmpeg_skill.join(body.input_paths, body.output_path, body.transition, body.transition_duration)


@router.post("/reframe")
def reframe(body: ReframeRequest, current_user=Depends(require_boss)):
    return ffmpeg_skill.reframe(body.input_path, body.output_path, body.aspect)


@router.post("/fit")
def fit(body: FitRequest, current_user=Depends(require_boss)):
    return ffmpeg_skill.fit(body.input_path, body.output_path, body.width, body.height, body.aspect, body.duration, body.method)


@router.post("/caption")
def caption(body: CaptionRequest, current_user=Depends(require_boss)):
    return ffmpeg_skill.caption(body.input_path, body.output_path, body.subtitle_path, body.text, body.font_size, body.position)


@router.post("/remove-silence")
def remove_silence(body: SilenceRequest, current_user=Depends(require_boss)):
    return ffmpeg_skill.remove_silence(body.input_path, body.output_path, body.threshold_db, body.min_silence_duration)


@router.post("/mix-audio")
def mix_audio(body: MixAudioRequest, current_user=Depends(require_boss)):
    return ffmpeg_skill.mix_audio(body.inputs, body.output_path)


@router.post("/normalize-audio")
def normalize_audio(body: NormalizeRequest, current_user=Depends(require_boss)):
    return ffmpeg_skill.normalize_audio(body.input_path, body.output_path, body.target_lufs)


@router.post("/sync")
def sync(body: SyncRequest, current_user=Depends(require_boss)):
    return ffmpeg_skill.sync(body.video_path, body.audio_path, body.output_path, body.offset)


@router.post("/overlay")
def overlay(body: OverlayRequest, current_user=Depends(require_boss)):
    return ffmpeg_skill.overlay(body.base_path, body.overlay_path, body.output_path, body.position, body.opacity)


@router.post("/color")
def color(body: ColorRequest, current_user=Depends(require_boss)):
    return ffmpeg_skill.color(body.input_path, body.output_path, body.brightness, body.contrast, body.saturation, body.hue, body.lut_path)


@router.post("/render")
def render(body: RenderRequest, current_user=Depends(require_boss)):
    return ffmpeg_skill.render(body.input_path, body.output_path, body.preset, body.width, body.height, body.fps, body.video_bitrate, body.audio_bitrate)


@router.post("/verify")
def verify(body: VerifyRequest):
    return render_verification_service.verify(body.output_path)


@router.post("/workflow")
def workflow(body: WorkflowRequest, current_user=Depends(require_boss)):
    return ffmpeg_skill.workflow(body.input_path, body.operations, body.output_path)


# --- OpenMontage adapter endpoints ---

@router.get("/openmontage/stages")
def om_stages():
    return openmontage_adapter.list_pipeline_stages()


@router.get("/openmontage/templates")
def om_templates():
    return openmontage_adapter.list_pipeline_templates()


@router.get("/openmontage/templates/{template_id}")
def om_template(template_id: str):
    t = openmontage_adapter.get_pipeline_template(template_id)
    if not t:
        raise HTTPException(status_code=404, detail="template not found")
    return t


@router.post("/openmontage/checkpoint")
def om_checkpoint(body: Dict[str, Any], current_user=Depends(require_boss)):
    project_id = body.get("project_id", "")
    stage = body.get("stage", "")
    state = body.get("state", {})
    return openmontage_adapter.create_checkpoint(project_id, stage, state)


@router.get("/openmontage/checkpoints/{project_id}")
def om_checkpoints(project_id: str):
    return openmontage_adapter.list_checkpoints(project_id)


@router.post("/openmontage/review-stage")
def om_review_stage(body: Dict[str, Any], current_user=Depends(require_boss)):
    stage = body.get("stage", "")
    artifacts = body.get("artifacts", {})
    return openmontage_adapter.review_stage(stage, artifacts)


@router.get("/openmontage/remotion-types")
def om_remotion_types():
    return openmontage_adapter.get_remotion_composition_types()


@router.get("/openmontage/hyperframes-types")
def om_hyperframes_types():
    return openmontage_adapter.get_hyperframes_types()


@router.get("/openmontage/whisperx-config")
def om_whisperx_config():
    return openmontage_adapter.get_whisperx_config()


@router.get("/openmontage/color-presets")
def om_color_presets():
    return openmontage_adapter.color_grading_presets()


@router.get("/openmontage/audio-config")
def om_audio_config():
    return openmontage_adapter.audio_production_config()


@router.get("/openmontage/subtitle-config")
def om_subtitle_config():
    return openmontage_adapter.subtitle_sync_config()


@router.get("/openmontage/status")
def om_status():
    return openmontage_adapter.status()


# --- Media probe endpoints ---

@router.post("/probe/black-frames")
def probe_black_frames(body: ProbeRequest):
    return media_probe_service.detect_black_frames(body.path)


@router.post("/probe/frozen-frames")
def probe_frozen_frames(body: ProbeRequest):
    return media_probe_service.detect_frozen_frames(body.path)


@router.post("/probe/audio-sync")
def probe_audio_sync(body: ProbeRequest):
    return media_probe_service.check_audio_sync(body.path)


# --- Render job endpoints ---

class RenderJobCreateRequest(BaseModel):
    timeline_id: str
    profile_id: Optional[str] = None

class RenderJobCancelRequest(BaseModel):
    job_id: str


@router.post("/render-jobs")
def create_render_job(body: RenderJobCreateRequest, db: Session = Depends(get_db),
                      workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    return render_job_service.create_job(db, workspace_id, body.timeline_id, body.profile_id)


@router.get("/render-jobs/{job_id}")
def get_render_job(job_id: str, db: Session = Depends(get_db)):
    result = render_job_service.get_job(db, job_id)
    if not result:
        raise HTTPException(status_code=404, detail="job not found")
    return result


@router.post("/render-jobs/{job_id}/cancel")
def cancel_render_job(job_id: str, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    ok = render_job_service.cancel_job(db, job_id)
    return {"cancelled": ok}


@router.post("/render-jobs/{job_id}/retry")
def retry_render_job(job_id: str, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    result = render_job_service.retry_job(db, job_id)
    if not result:
        raise HTTPException(status_code=400, detail="cannot retry job")
    return result


@router.get("/render-jobs")
def list_render_jobs(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return render_job_service.list_jobs(db, workspace_id)


# --- Media artifact endpoints ---

@router.get("/artifacts")
def list_artifacts(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return media_artifact_service.list_artifacts(db, workspace_id)


@router.post("/artifacts/verify")
def verify_artifact(body: Dict[str, str]):
    storage_key = body.get("storage_key", "")
    return media_artifact_service.verify_artifact(storage_key)


@router.post("/artifacts/rights")
def check_artifact_rights(body: Dict[str, str], db: Session = Depends(get_db)):
    asset_id = body.get("asset_id", "")
    return media_artifact_service.check_rights(db, asset_id)


# --- Scene detection (PySceneDetect with FFmpeg fallback) ---

class SceneDetectRequest(BaseModel):
    input_path: str
    threshold: float = 27.0
    min_scene_len: int = 15
    adaptive: bool = False
    generate_thumbnails: bool = True


@router.post("/scenes/detect")
def detect_scenes(body: SceneDetectRequest):
    return scene_detection_service.detect(
        body.input_path, threshold=body.threshold, min_scene_len=body.min_scene_len,
        adaptive=body.adaptive, generate_thumbnails=body.generate_thumbnails)


# --- OpenTimelineIO adapter ---

class OTIOExportRequest(BaseModel):
    timeline: Dict[str, Any]

class OTIOImportRequest(BaseModel):
    otio: Dict[str, Any]


@router.post("/timeline/export-otio")
def export_otio_ep(body: OTIOExportRequest):
    return timeline_otio.export_otio(body.timeline)


@router.post("/timeline/import-otio")
def import_otio_ep(body: OTIOImportRequest):
    return timeline_otio.import_otio(body.otio)


# --- Speech adapter ---

class TranscribeRequest(BaseModel):
    input_path: str
    language: Optional[str] = None


@router.get("/speech/capabilities")
def speech_capabilities():
    return speech_adapter.capabilities()


@router.post("/speech/transcribe")
def speech_transcribe(body: TranscribeRequest):
    return speech_adapter.transcribe(body.input_path, body.language)


# --- Provider health ---

@router.get("/providers/health")
def providers_health():
    return {
        "scene_detection": scene_detection_service.capabilities(),
        "opentimelineio": timeline_otio.capabilities(),
        "speech": speech_adapter.capabilities(),
        "comfyui": comfyui_provider.health(),
    }


# --- Unified production pipeline ---

class PipelineRunRequest(BaseModel):
    input_path: str
    options: Dict[str, Any] = {}
    project_id: Optional[str] = None


@router.post("/pipeline/run")
def run_pipeline(body: PipelineRunRequest, db: Session = Depends(get_db),
                 workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    return production_pipeline_service.run(
        db, workspace_id, body.input_path, options=body.options,
        project_id=body.project_id, actor_id=str(current_user.id))


@router.get("/pipeline/runs")
def list_pipeline_runs(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return production_pipeline_service.list(db, workspace_id)


@router.get("/pipeline/runs/{run_id}")
def get_pipeline_run(run_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    run = production_pipeline_service.get(db, workspace_id, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="pipeline run not found")
    return run


# --- Status endpoint ---

@router.get("/status")
def status():
    return {
        "ffmpeg_skill": "available",
        "openmontage": openmontage_adapter.status(),
        "media_probe": "available",
        "render_job": "available",
        "media_artifact": "available",
        "render_verification": "available",
        "scene_detection": scene_detection_service.capabilities(),
        "opentimelineio": timeline_otio.capabilities(),
        "speech": speech_adapter.capabilities(),
        "comfyui": comfyui_provider.health(),
        "production_pipeline": "available",
    }
