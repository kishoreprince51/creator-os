"""Video Studio API: durable jobs for faceless, text-to-video and image-to-video."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.models import MediaAsset, VideoJob
from app.services import video_jobs, video_providers
from app.services.media_service import create_asset
from app.services.media_storage import storage_root

router = APIRouter(prefix="/video-engine", tags=["video-engine"])

MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_AUDIO_BYTES = 100 * 1024 * 1024
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".ogg", ".aac", ".flac"}


class EstimateRequest(BaseModel):
    provider: str
    workflow_type: str
    duration_seconds: float = 5.0


class JobCreateRequest(BaseModel):
    workflow_type: str = "faceless"
    provider: Optional[str] = None
    prompt: Optional[str] = None
    project_id: Optional[str] = None
    input_assets: List[Dict[str, str]] = []
    image_asset_id: Optional[str] = None
    parameters: Dict[str, Any] = {}
    approved_cost: bool = False
    start_async: bool = False


class JobEditRequest(BaseModel):
    scene_order: Optional[List[int]] = None
    scene_images: Optional[List[str]] = None
    scene_texts: Optional[List[str]] = None
    script: Optional[str] = None
    prompt: Optional[str] = None
    voiceover_asset_id: Optional[str] = None
    music_asset_id: Optional[str] = None
    subtitles: Optional[bool] = None
    subtitle_chars: Optional[int] = None
    subtitle_font_size: Optional[int] = None
    subtitle_position: Optional[str] = None
    transition: Optional[str] = None
    music_volume: Optional[float] = None


class ApprovalRequest(BaseModel):
    action: str  # approve | reject | request_revision
    kind: str = "final"  # final | publish
    note: Optional[str] = None


@router.get("/status")
def status(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    jobs = db.query(VideoJob).filter(VideoJob.workspace_id == workspace_id).all()
    counts: Dict[str, int] = {}
    for j in jobs:
        counts[j.status] = counts.get(j.status, 0) + 1
    return {
        "engine": "video_engine",
        "hardware": video_jobs.hardware_report(),
        "providers": video_providers.list_providers(),
        "job_counts": counts,
        "spending_limit_usd": float(__import__("os").getenv("VIDEO_SPENDING_LIMIT_USD", "0") or 0),
        "max_concurrent_jobs": int(__import__("os").getenv("VIDEO_MAX_CONCURRENT_JOBS", "1") or 1),
        "workflows": {
            "faceless": {"available": True, "requires_paid_api": False, "provider": "local_faceless"},
            "text_to_video": {"available": any(p["configured"] and "text_to_video" in p["modes"] for p in video_providers.list_providers()), "requires_paid_api": "optional"},
            "image_to_video": {"available": any(p["configured"] and "image_to_video" in p["modes"] for p in video_providers.list_providers()), "requires_paid_api": "optional"},
        },
    }


@router.get("/providers")
def providers():
    return video_providers.list_providers()


@router.get("/providers/{name}/health")
def provider_health(name: str):
    p = video_providers.get_provider(name)
    if not p:
        raise HTTPException(404, "provider not found")
    health = p.health() if hasattr(p, "health") else {"status": "UNKNOWN"}
    return {"descriptor": p.descriptor(), "health": health}


@router.post("/estimate")
def estimate(body: EstimateRequest):
    res = video_jobs.estimate(body.provider, body.workflow_type, body.duration_seconds)
    if not res.get("ok"):
        raise HTTPException(400, res.get("error", "cannot estimate"))
    return res


@router.post("/assets/upload", status_code=201)
def upload_asset(kind: str = Form(...), file: UploadFile = File(...),
                 project_id: Optional[str] = Form(None), db: Session = Depends(get_db),
                 workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    if kind not in ("image", "audio"):
        raise HTTPException(400, "kind must be image or audio")
    filename = file.filename or ""
    ext = Path(filename).suffix.lower()
    if kind == "image" and ext not in IMAGE_EXTS:
        raise HTTPException(400, f"Unsupported image format {ext}. Supported: PNG, JPEG, WebP.")
    if kind == "audio" and ext not in AUDIO_EXTS:
        raise HTTPException(400, f"Unsupported audio format {ext}. Supported: WAV, MP3, M4A, OGG, AAC, FLAC.")
    raw = file.file.read(MAX_IMAGE_BYTES if kind == "image" else MAX_AUDIO_BYTES + 1)
    limit = MAX_IMAGE_BYTES if kind == "image" else MAX_AUDIO_BYTES
    if len(raw) > limit:
        raise HTTPException(413, f"file exceeds maximum size of {limit // (1024 * 1024)} MB")
    if kind == "image":
        try:
            from PIL import Image
            import io
            with Image.open(io.BytesIO(raw)) as im:
                fmt = (im.format or "").upper()
                im.verify()
            with Image.open(io.BytesIO(raw)) as im2:
                width, height = im2.size
        except Exception:
            raise HTTPException(400, "File is not a decodable PNG, JPEG or WebP image")
        allowed_formats = {".png": {"PNG"}, ".jpg": {"JPEG"}, ".jpeg": {"JPEG"}, ".webp": {"WEBP"}}
        if fmt not in allowed_formats.get(ext, set()):
            raise HTTPException(400, f"File content format {fmt} does not match extension {ext}")
    else:
        width = height = None
    try:
        asset = create_asset(db, workspace_id, project_id, current_user.id, filename, raw)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    if (kind == "image" and asset.media_type != "image") or (kind == "audio" and asset.media_type != "audio"):
        raise HTTPException(400, f"File content does not match a valid {kind}")
    return {"asset_id": str(asset.id), "filename": asset.original_filename, "media_type": asset.media_type,
            "mime_type": asset.mime_type, "file_size": asset.file_size,
            "width": width, "height": height, "status": asset.status}


@router.get("/assets")
def list_assets(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    rows = db.query(MediaAsset).filter(MediaAsset.workspace_id == workspace_id,
                                       MediaAsset.status != "DELETED").order_by(MediaAsset.created_at.desc()).limit(100).all()
    return [{"asset_id": str(a.id), "filename": a.original_filename, "media_type": a.media_type,
             "mime_type": a.mime_type, "file_size": a.file_size, "duration": a.duration,
             "created_at": a.created_at.isoformat() if a.created_at else None} for a in rows]


@router.post("/jobs", status_code=201)
def create_job(body: JobCreateRequest, db: Session = Depends(get_db),
               workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    data = body.model_dump()
    job, err, code = video_jobs.create_job(db, workspace_id, str(current_user.id), data)
    if err:
        raise HTTPException(status_code=code, detail=err)
    if body.start_async:
        video_jobs.enqueue_job(job["id"])
    return job


@router.get("/jobs")
def list_jobs(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    rows = db.query(VideoJob).filter(VideoJob.workspace_id == workspace_id).order_by(VideoJob.created_at.desc()).limit(100).all()
    return [video_jobs.job_to_dict(j) for j in rows]


@router.get("/jobs/{job_id}")
def get_job(job_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    job = db.query(VideoJob).filter(VideoJob.id == job_id, VideoJob.workspace_id == workspace_id).first()
    if not job:
        raise HTTPException(404, "job not found")
    return video_jobs.job_to_dict(job)


@router.post("/jobs/{job_id}/run")
def run_job(job_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
            current_user=Depends(require_boss)):
    job = db.query(VideoJob).filter(VideoJob.id == job_id, VideoJob.workspace_id == workspace_id).first()
    if not job:
        raise HTTPException(404, "job not found")
    res = video_jobs.execute_job(job_id, db)
    if res.get("error") == "job not found":
        raise HTTPException(404, "job not found")
    if res.get("error") in ("job already active", "job is already running"):
        raise HTTPException(409, res["error"])
    if res.get("error") == "job already succeeded":
        return res.get("job", res)
    if res.get("error") == "CONCURRENCY_LIMIT":
        raise HTTPException(429, "Concurrency limit reached; job stays queued")
    return res


@router.post("/jobs/{job_id}/enqueue")
def enqueue_job(job_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
                current_user=Depends(require_boss)):
    job = db.query(VideoJob).filter(VideoJob.id == job_id, VideoJob.workspace_id == workspace_id).first()
    if not job:
        raise HTTPException(404, "job not found")
    if job.status != "QUEUED":
        raise HTTPException(400, f"job is {job.status}, not QUEUED")
    video_jobs.enqueue_job(job_id)
    return {"enqueued": True, "job_id": job_id}


@router.post("/jobs/process-queue")
def process_queue(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
                  current_user=Depends(require_boss)):
    return video_jobs.process_queue(db, workspace_id)


@router.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
               current_user=Depends(require_boss)):
    res = video_jobs.cancel_job(db, workspace_id, job_id)
    if not res:
        raise HTTPException(404, "job not found")
    return res


@router.post("/jobs/{job_id}/retry")
def retry_job(job_id: str, run_now: bool = True, db: Session = Depends(get_db),
              workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    res, err = video_jobs.retry_job(db, workspace_id, job_id, run_now=run_now)
    if err:
        raise HTTPException(400, err)
    return res


@router.patch("/jobs/{job_id}")
def edit_job(job_id: str, body: JobEditRequest, db: Session = Depends(get_db),
             workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    changes = body.model_dump(exclude_none=True)
    res, err = video_jobs.edit_job(db, workspace_id, job_id, changes)
    if err:
        raise HTTPException(400, err)
    return res


@router.post("/jobs/{job_id}/approval")
def approval(job_id: str, body: ApprovalRequest, db: Session = Depends(get_db),
             workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    res, err = video_jobs.decide_approval(db, workspace_id, job_id, body.action, kind=body.kind,
                                          note=body.note, actor=str(current_user.id))
    if err:
        raise HTTPException(400, err)
    return res


def _auth_user(request: Request, token: Optional[str], db: Session):
    from app.models import User
    from app.utils.security import decode_access_token
    auth = request.headers.get("authorization", "")
    raw = token or (auth.split(" ", 1)[1].strip() if auth.lower().startswith("bearer ") else None) or request.cookies.get("access_token")
    user_id = decode_access_token(raw) if raw else None
    if not user_id:
        raise HTTPException(401, "Not authenticated")
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()  # noqa: E712
    if not user:
        raise HTTPException(401, "Not authenticated")
    return user


@router.get("/jobs/{job_id}/output")
def job_output(job_id: str, request: Request, token: Optional[str] = None, db: Session = Depends(get_db)):
    user = _auth_user(request, token, db)
    job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
    if not job or not job.output_path:
        raise HTTPException(404, "output not found")
    allowed = user.is_superuser or any(str(w.id) == str(job.workspace_id) for w in user.workspaces)
    if not allowed:
        raise HTTPException(404, "output not found")
    path = (storage_root() / job.output_path).resolve()
    try:
        path.relative_to(storage_root().resolve())
    except ValueError:
        raise HTTPException(404, "output not found")
    if not path.exists():
        raise HTTPException(404, "output file missing")
    return FileResponse(str(path), media_type="video/mp4", filename=f"creatoros_{job_id[:8]}.mp4")


@router.get("/jobs/{job_id}/thumbnail")
def job_thumbnail(job_id: str, request: Request, token: Optional[str] = None, db: Session = Depends(get_db)):
    user = _auth_user(request, token, db)
    job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
    if not job or not job.thumbnail_path:
        raise HTTPException(404, "thumbnail not found")
    allowed = user.is_superuser or any(str(w.id) == str(job.workspace_id) for w in user.workspaces)
    if not allowed:
        raise HTTPException(404, "thumbnail not found")
    path = (storage_root() / job.thumbnail_path).resolve()
    try:
        path.relative_to(storage_root().resolve())
    except ValueError:
        raise HTTPException(404, "thumbnail not found")
    if not path.exists():
        raise HTTPException(404, "thumbnail not found")
    return FileResponse(str(path), media_type="image/jpeg")
