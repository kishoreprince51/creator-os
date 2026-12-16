import uuid
import os
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_workspace_id, require_boss, get_current_user
from app.models import MediaAsset, MediaProcessingRun, MediaFrame, MediaScene, Transcript, TranscriptSegment, MediaAnalysis, MediaRights, MediaStream
from app.services.media_service import (
    create_asset, run_metadata, run_audio_extraction, run_transcription,
    run_frame_extraction, run_scene_detection, run_video_analysis, run_audio_analysis,
    run_full_pipeline, storage,
)
from app.services.media_storage import LocalMediaStorage

router = APIRouter(prefix="/media", tags=["media"])
storage = LocalMediaStorage()


@router.post("/upload")
def upload_media(file: UploadFile = File(...), project_id: str = Form(None), db: Session = Depends(get_db),
                workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    data = file.file.read()
    try:
        asset = create_asset(db, workspace_id, project_id, current_user.id, file.filename, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"asset_id": str(asset.id), "status": asset.status}


@router.get("")
def list_media(project_id: str = None, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    q = db.query(MediaAsset).filter(MediaAsset.workspace_id == workspace_id)
    if project_id:
        q = q.filter(MediaAsset.project_id == project_id)
    items = q.order_by(MediaAsset.created_at.desc()).all()
    return [{"id": str(a.id), "filename": a.original_filename, "media_type": a.media_type, "status": a.status,
             "duration": a.duration, "file_size": a.file_size, "permission_status": a.permission_status,
             "created_at": a.created_at.isoformat() if a.created_at else None} for a in items]


@router.get("/{asset_id}/content")
def media_content(asset_id: str, request: Request, token: str = None, db: Session = Depends(get_db)):
    """Stream the stored file so the studio can preview video and images.
    Auth comes from the bearer header, the cookie, or a short-lived ?token= value
    because HTML media elements cannot send an Authorization header."""
    from fastapi.responses import FileResponse
    from app.utils.security import decode_access_token
    auth = request.headers.get("authorization", "")
    raw = token or (auth.split(" ", 1)[1].strip() if auth.lower().startswith("bearer ") else None) or request.cookies.get("access_token")
    user_id = decode_access_token(raw) if raw else None
    if not user_id:
        raise HTTPException(status_code=401, detail="Not authenticated")
    from app.models import User
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()  # noqa: E712
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    allowed = user.is_superuser or any(str(w.id) == str(asset.workspace_id) for w in user.workspaces)
    if not allowed:
        raise HTTPException(status_code=404, detail="not found")
    path = storage.get(asset.internal_storage_key)
    if not path.exists():
        raise HTTPException(status_code=404, detail="file not found")
    return FileResponse(str(path), media_type=asset.mime_type or "application/octet-stream")


@router.get("/{asset_id}")
def get_media(asset_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    return {
        "id": str(asset.id), "filename": asset.original_filename, "media_type": asset.media_type,
        "mime_type": asset.mime_type, "file_size": asset.file_size, "duration": asset.duration,
        "status": asset.status, "permission_status": asset.permission_status,
        "storage_key": asset.internal_storage_key,
    }


@router.patch("/{asset_id}")
def patch_media(asset_id: str, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    if "original_filename" in body:
        asset.original_filename = body["original_filename"]
    if "permission_status" in body:
        asset.permission_status = body["permission_status"]
    db.commit()
    return {"ok": True}


@router.delete("/{asset_id}")
def delete_media(asset_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    # soft delete: mark status
    asset.status = "DELETED"
    db.commit()
    return {"ok": True}


@router.post("/{asset_id}/process")
def process_media(asset_id: str, body: dict = {}, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    operations = body.get("operations", ["metadata", "audio_extraction", "transcription", "frame_extraction", "scene_detection", "video_analysis", "audio_analysis"])
    options = body.get("options", {})
    result = run_full_pipeline(asset, db, operations, options)
    return result


@router.get("/{asset_id}/processing")
def processing_status(asset_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    runs = db.query(MediaProcessingRun).filter(MediaProcessingRun.asset_id == asset.id).order_by(MediaProcessingRun.started_at.desc()).all()
    return {
        "status": asset.status,
        "runs": [{"id": str(r.id), "type": r.processing_type, "status": r.status, "error": r.error_details,
                  "started_at": r.started_at.isoformat() if r.started_at else None,
                  "completed_at": r.completed_at.isoformat() if r.completed_at else None} for r in runs],
    }


@router.post("/{asset_id}/cancel")
def cancel_processing(asset_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    # mark running runs as cancelled
    runs = db.query(MediaProcessingRun).filter(MediaProcessingRun.asset_id == asset_id, MediaProcessingRun.status == "RUNNING").all()
    for r in runs:
        r.status = "CANCELLED"
        r.completed_at = r.completed_at or None
    db.commit()
    return {"cancelled": len(runs)}


@router.post("/{asset_id}/retry")
def retry_processing(asset_id: str, body: dict = {}, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    return process_media(asset_id, body, db, workspace_id, current_user)


@router.get("/{asset_id}/metadata")
def get_metadata(asset_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    streams = db.query(MediaStream).filter(MediaStream.asset_id == asset.id).all()
    return {
        "duration": asset.duration,
        "file_size": asset.file_size,
        "streams": [{"index": s.stream_index, "type": s.stream_type, "codec": s.codec, "width": s.width,
                     "height": s.height, "frame_rate": s.frame_rate, "sample_rate": s.sample_rate,
                     "channels": s.channels, "bitrate": s.bitrate} for s in streams],
    }


@router.post("/{asset_id}/transcribe")
def transcribe_media(asset_id: str, body: dict = {}, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    try:
        run_transcription(asset, db, language=body.get("language", "auto"))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return {"status": "COMPLETED"}


@router.get("/{asset_id}/transcript")
def get_transcript(asset_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    t = db.query(Transcript).filter(Transcript.asset_id == asset.id).order_by(Transcript.created_at.desc()).first()
    if not t:
        return {"transcript": None}
    segs = db.query(TranscriptSegment).filter(TranscriptSegment.transcript_id == t.id).order_by(TranscriptSegment.segment_index).all()
    return {
        "id": str(t.id), "language": t.language, "model_name": t.model_name, "model_version": t.model_version,
        "full_text": t.full_text, "version": t.transcript_version,
        "segments": [{"index": s.segment_index, "start": s.start_time, "end": s.end_time, "text": s.text, "speaker": s.speaker_id} for s in segs],
    }


@router.patch("/{asset_id}/transcript")
def patch_transcript(asset_id: str, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    t = db.query(Transcript).filter(Transcript.asset_id == asset.id).order_by(Transcript.created_at.desc()).first()
    if not t:
        raise HTTPException(status_code=404, detail="no transcript")
    # create new version
    segs = db.query(TranscriptSegment).filter(TranscriptSegment.transcript_id == t.id).order_by(TranscriptSegment.segment_index).all()
    new_t = Transcript(asset_id=asset.id, model_name=t.model_name, model_version=t.model_version,
                       language=t.language, full_text=body.get("full_text", t.full_text),
                       transcript_version=t.transcript_version + 1, status="COMPLETED")
    db.add(new_t); db.flush()
    for s in segs:
        db.add(TranscriptSegment(transcript_id=new_t.id, segment_index=s.segment_index, start_time=s.start_time,
                                 end_time=s.end_time, text=s.text, speaker_id=s.speaker_id, confidence=s.confidence))
    # apply segment edits if provided
    if "segments" in body:
        # replace
        db.query(TranscriptSegment).filter(TranscriptSegment.transcript_id == new_t.id).delete()
        for i, seg in enumerate(body["segments"]):
            db.add(TranscriptSegment(transcript_id=new_t.id, segment_index=i,
                                     start_time=seg.get("start", 0), end_time=seg.get("end", 0),
                                     text=seg.get("text", ""), speaker_id=seg.get("speaker")))
    db.commit()
    return {"version": new_t.transcript_version}


@router.get("/{asset_id}/transcript/export")
def export_transcript(asset_id: str, format: str = Query("srt"), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    t = db.query(Transcript).filter(Transcript.asset_id == asset.id).order_by(Transcript.created_at.desc()).first()
    if not t:
        raise HTTPException(status_code=404, detail="no transcript")
    segs = db.query(TranscriptSegment).filter(TranscriptSegment.transcript_id == t.id).order_by(TranscriptSegment.segment_index).all()
    seg_list = [{"start": s.start_time, "end": s.end_time, "text": s.text} for s in segs]
    from app.services.transcription import export_srt, export_vtt
    if format == "vtt":
        content = export_vtt(seg_list)
        media = "text/vtt"
    elif format == "txt":
        content = t.full_text or ""
        media = "text/plain"
    else:
        content = export_srt(seg_list)
        media = "application/x-subrip"
    from fastapi.responses import Response
    return Response(content=content, media_type=media)


@router.post("/{asset_id}/frames/extract")
def extract_frames(asset_id: str, body: dict = {}, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    try:
        run_frame_extraction(asset, db, interval=body.get("interval_seconds", 5), max_frames=body.get("max_frames", 100))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return {"status": "COMPLETED"}


@router.get("/{asset_id}/frames")
def list_frames(asset_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    frames = db.query(MediaFrame).filter(MediaFrame.asset_id == asset.id).all()
    return [{"id": str(f.id), "timestamp": f.timestamp, "storage_key": f.storage_key, "width": f.width, "height": f.height} for f in frames]


@router.get("/{asset_id}/scenes")
def list_scenes(asset_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    scenes = db.query(MediaScene).filter(MediaScene.asset_id == asset.id).all()
    return [{"id": str(s.id), "start": s.start_time, "end": s.end_time, "representative_frame_id": str(s.representative_frame_id) if s.representative_frame_id else None, "description": s.description, "confidence": s.confidence} for s in scenes]


@router.patch("/scenes/{scene_id}")
def patch_scene(scene_id: str, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    scene = db.query(MediaScene).filter(MediaScene.id == scene_id).first()
    if not scene:
        raise HTTPException(status_code=404, detail="not found")
    asset = db.query(MediaAsset).filter(MediaAsset.id == scene.asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    if "start_time" in body: scene.start_time = body["start_time"]
    if "end_time" in body: scene.end_time = body["end_time"]
    if "description" in body: scene.description = body["description"]
    db.commit()
    return {"ok": True}


@router.post("/{asset_id}/analyze")
def analyze_media(asset_id: str, body: dict = {}, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    ops = body.get("operations", ["video_analysis", "audio_analysis"])
    results = {}
    if "video_analysis" in ops:
        try:
            run_video_analysis(asset, db)
            results["video_analysis"] = "COMPLETED"
        except Exception as e:
            results["video_analysis"] = f"FAILED: {e}"
    if "audio_analysis" in ops:
        try:
            run_audio_analysis(asset, db)
            results["audio_analysis"] = "COMPLETED"
        except Exception as e:
            results["audio_analysis"] = f"FAILED: {e}"
    return results


@router.get("/{asset_id}/analysis")
def get_analysis(asset_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    analyses = db.query(MediaAnalysis).filter(MediaAnalysis.asset_id == asset.id).all()
    return [{"id": str(a.id), "type": a.analysis_type, "model": a.model_name, "result": a.structured_result,
             "confidence": a.confidence, "limitations": a.limitations, "created_at": a.created_at.isoformat() if a.created_at else None} for a in analyses]


@router.get("/{asset_id}/rights")
def get_rights(asset_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    r = db.query(MediaRights).filter(MediaRights.asset_id == asset.id).first()
    if not r:
        return {}
    return {"permission_status": r.permission_status, "owner": r.owner, "source_type": r.source_type,
            "source_url": r.source_url, "license_reference": r.license_reference,
            "commercial_permission": r.commercial_permission, "modification_permission": r.modification_permission,
            "distribution_permission": r.distribution_permission, "consent_status": r.consent_status,
            "attribution_requirements": r.attribution_requirements}


@router.patch("/{asset_id}/rights")
def patch_rights(asset_id: str, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="not found")
    r = db.query(MediaRights).filter(MediaRights.asset_id == asset.id).first()
    if not r:
        r = MediaRights(asset_id=asset.id)
        db.add(r)
    for k, v in body.items():
        if hasattr(r, k):
            setattr(r, k, v)
    if "permission_status" in body:
        asset.permission_status = body["permission_status"]
    db.commit()
    return {"ok": True}


# Serve file
from fastapi.responses import FileResponse

@router.get("/files/{path:path}")
def serve_file(path: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    # basic: find asset by storage key? We'll just serve if path under root
    full = storage.get(path)
    if not full.exists():
        raise HTTPException(status_code=404, detail="not found")
    return FileResponse(str(full))
