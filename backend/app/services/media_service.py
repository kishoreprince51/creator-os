import os
import uuid
import hashlib
from pathlib import Path
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import (
    MediaAsset, MediaStream, MediaProcessingRun, MediaDerivative,
    Transcript, TranscriptSegment, MediaFrame, MediaScene,
    MediaAnalysis, MediaRights,
)
from app.services.media_storage import LocalMediaStorage
from app.services.media_validation import validate_size, validate_extension, validate_mime
from app.services import ffmpeg_service as ff
from app.services import transcription as tr
from app.services import audio_analysis as aa
from app.services import video_analysis as va


storage = LocalMediaStorage()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def create_asset(db: Session, workspace_id, project_id, user_id, filename, data: bytes) -> MediaAsset:
    validate_size(len(data))
    ext = validate_extension(filename)
    mime = validate_mime(data[:64], ext)
    asset_id = uuid.uuid4()
    key = f"workspaces/{workspace_id}/projects/{project_id or 'none'}/originals/{asset_id}{ext}"
    storage.save(key, data)
    asset = MediaAsset(
        id=asset_id,
        workspace_id=workspace_id,
        project_id=project_id,
        uploaded_by=user_id,
        original_filename=filename,
        internal_storage_key=key,
        media_type="video" if mime.startswith("video") else ("audio" if mime.startswith("audio") else "image"),
        mime_type=mime,
        file_size=len(data),
        checksum=hashlib.sha256(data).hexdigest(),
        status="UPLOADED",
    )
    db.add(asset)
    db.flush()
    # rights default
    rights = MediaRights(asset_id=asset.id, owner=str(user_id), source_type="upload", permission_status="USER_OWNED",
                        commercial_permission="allowed", modification_permission="allowed", distribution_permission="allowed")
    db.add(rights)
    db.commit()
    db.refresh(asset)
    return asset


def run_metadata(asset: MediaAsset, db: Session) -> MediaProcessingRun:
    run = MediaProcessingRun(asset_id=asset.id, processing_type="metadata", status="RUNNING", started_at=datetime.utcnow())
    db.add(run); db.commit(); db.refresh(run)
    try:
        path = storage.get(asset.internal_storage_key)
        info = ff.probe(str(path))
        fmt = info.get("format", {})
        asset.duration = float(fmt.get("duration")) if fmt.get("duration") else None
        # streams
        db.query(MediaStream).filter(MediaStream.asset_id == asset.id).delete()
        for s in info.get("streams", []):
            st = MediaStream(
                asset_id=asset.id,
                stream_index=s.get("index", 0),
                stream_type=s.get("codec_type", "unknown"),
                codec=s.get("codec_name"),
                width=s.get("width"),
                height=s.get("height"),
                frame_rate=_parse_fps(s.get("r_frame_rate")),
                sample_rate=int(s.get("sample_rate")) if s.get("sample_rate") else None,
                channels=s.get("channels"),
                bitrate=int(s.get("bit_rate")) if s.get("bit_rate") else None,
                metadata_json=s,
            )
            db.add(st)
        asset.status = "METADATA_EXTRACTION"
        run.status = "COMPLETED"
        run.completed_at = datetime.utcnow()
        run.software_versions = {"ffprobe": ff.FFPROBE}
        db.commit()
    except Exception as e:
        run.status = "FAILED"
        run.error_details = str(e)
        run.completed_at = datetime.utcnow()
        db.commit()
        raise
    return run


def _parse_fps(val):
    if not val:
        return None
    try:
        if "/" in str(val):
            a, b = val.split("/")
            return float(a) / float(b)
        return float(val)
    except Exception:
        return None


def run_audio_extraction(asset: MediaAsset, db: Session) -> MediaProcessingRun:
    run = MediaProcessingRun(asset_id=asset.id, processing_type="audio_extraction", status="RUNNING", started_at=datetime.utcnow())
    db.add(run); db.commit(); db.refresh(run)
    try:
        src = storage.get(asset.internal_storage_key)
        out_key = f"workspaces/{asset.workspace_id}/projects/{asset.project_id or 'none'}/audio/{asset.id}/audio.wav"
        out_path = storage.get(out_key)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        ff.extract_audio(str(src), str(out_path))
        deriv = MediaDerivative(source_asset_id=asset.id, derivative_type="audio_wav", storage_key=out_key,
                               file_size=out_path.stat().st_size if out_path.exists() else None,
                               checksum=sha256_file(out_path) if out_path.exists() else None)
        db.add(deriv)
        run.status = "COMPLETED"
        run.completed_at = datetime.utcnow()
        db.commit()
        return run, out_key
    except Exception as e:
        run.status = "FAILED"
        run.error_details = str(e)
        run.completed_at = datetime.utcnow()
        db.commit()
        raise


def run_transcription(asset: MediaAsset, db: Session, language: str = "auto", audio_key: str = None) -> MediaProcessingRun:
    run = MediaProcessingRun(asset_id=asset.id, processing_type="transcription", status="RUNNING", started_at=datetime.utcnow())
    db.add(run); db.commit(); db.refresh(run)
    try:
        if not audio_key:
            # find derivative
            deriv = db.query(MediaDerivative).filter(MediaDerivative.source_asset_id == asset.id, MediaDerivative.derivative_type == "audio_wav").first()
            audio_key = deriv.storage_key if deriv else None
        if not audio_key:
            # extract
            r, audio_key = run_audio_extraction(asset, db)
        audio_path = storage.get(audio_key)
        result = tr.transcribe(str(audio_path), language if language != "auto" else None)
        # versioning: increment
        ver = db.query(Transcript).filter(Transcript.asset_id == asset.id).count() + 1
        transcript = Transcript(
            asset_id=asset.id,
            model_name=result["model_name"],
            model_version=result["model_version"],
            language=result["language"],
            full_text=result["full_text"],
            transcript_version=ver,
            status="COMPLETED",
        )
        db.add(transcript); db.flush()
        for seg in result["segments"]:
            db.add(TranscriptSegment(
                transcript_id=transcript.id,
                segment_index=seg["index"],
                start_time=seg["start"],
                end_time=seg["end"],
                text=seg["text"],
                confidence=None,
            ))
        run.status = "COMPLETED"
        run.completed_at = datetime.utcnow()
        run.parameters = {"language": language}
        db.commit()
        return run
    except Exception as e:
        run.status = "FAILED"
        run.error_details = str(e)
        run.completed_at = datetime.utcnow()
        db.commit()
        raise


def run_frame_extraction(asset: MediaAsset, db: Session, interval: float = 5.0, max_frames: int = 100) -> MediaProcessingRun:
    run = MediaProcessingRun(asset_id=asset.id, processing_type="frame_extraction", status="RUNNING", started_at=datetime.utcnow())
    db.add(run); db.commit(); db.refresh(run)
    try:
        src = storage.get(asset.internal_storage_key)
        out_dir = f"workspaces/{asset.workspace_id}/projects/{asset.project_id or 'none'}/frames/{asset.id}"
        out_path = storage.get(out_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        frames = ff.extract_frames_interval(str(src), str(out_path), interval_seconds=interval, max_frames=max_frames)
        for fpath, ts in frames:
            rel = str(Path(fpath).relative_to(storage.root)).replace("\\", "/")
            # store relative key
            key = rel
            # ensure derivative? frame is derivative
            db.add(MediaFrame(
                asset_id=asset.id,
                timestamp=ts,
                storage_key=key,
                width=None, height=None,
                extraction_method="interval",
                processing_run_id=run.id,
            ))
        run.status = "COMPLETED"
        run.completed_at = datetime.utcnow()
        run.parameters = {"interval": interval, "max_frames": max_frames, "count": len(frames)}
        db.commit()
        return run
    except Exception as e:
        run.status = "FAILED"
        run.error_details = str(e)
        run.completed_at = datetime.utcnow()
        db.commit()
        raise


def run_scene_detection(asset: MediaAsset, db: Session, threshold: float = 0.3, min_scene: float = 1.0) -> MediaProcessingRun:
    run = MediaProcessingRun(asset_id=asset.id, processing_type="scene_detection", status="RUNNING", started_at=datetime.utcnow())
    db.add(run); db.commit(); db.refresh(run)
    try:
        src = storage.get(asset.internal_storage_key)
        scenes = ff.scene_detect(str(src), threshold=threshold, min_scene=min_scene)
        # map representative frame: nearest extracted frame
        frames = db.query(MediaFrame).filter(MediaFrame.asset_id == asset.id).all()
        for s, e in scenes:
            rep = None
            # find frame with timestamp closest to s
            if frames:
                rep = min(frames, key=lambda f: abs(f.timestamp - s))
            db.add(MediaScene(
                asset_id=asset.id,
                start_time=s,
                end_time=e,
                representative_frame_id=rep.id if rep else None,
                detection_method="ffmpeg_scene",
                confidence=threshold,
            ))
        run.status = "COMPLETED"
        run.completed_at = datetime.utcnow()
        run.parameters = {"threshold": threshold, "min_scene": min_scene, "count": len(scenes)}
        db.commit()
        return run
    except Exception as e:
        run.status = "FAILED"
        run.error_details = str(e)
        run.completed_at = datetime.utcnow()
        db.commit()
        raise


def run_video_analysis(asset: MediaAsset, db: Session) -> MediaProcessingRun:
    run = MediaProcessingRun(asset_id=asset.id, processing_type="video_analysis", status="RUNNING", started_at=datetime.utcnow())
    db.add(run); db.commit(); db.refresh(run)
    try:
        # get transcript
        transcript = db.query(Transcript).filter(Transcript.asset_id == asset.id).order_by(Transcript.created_at.desc()).first()
        text = transcript.full_text if transcript else ""
        scenes = db.query(MediaScene).filter(MediaScene.asset_id == asset.id).all()
        frames = db.query(MediaFrame).filter(MediaFrame.asset_id == asset.id).all()
        scene_list = [{"start_time": s.start_time, "end_time": s.end_time, "representative_frame_id": s.representative_frame_id, "confidence": s.confidence} for s in scenes]
        frame_list = [{"id": str(f.id), "timestamp": f.timestamp} for f in frames]
        result = va.analyze(str(asset.id), text, scene_list, frame_list)
        db.add(MediaAnalysis(
            asset_id=asset.id,
            analysis_type="video_analysis",
            model_name=result["model_name"],
            model_version=result["model_version"],
            structured_result=result,
            evidence_references={"frame_ids": [f["id"] for f in frame_list]},
            confidence=result["confidence"],
            limitations=result["limitations"],
        ))
        run.status = "COMPLETED"
        run.completed_at = datetime.utcnow()
        db.commit()
        return run
    except Exception as e:
        run.status = "FAILED"
        run.error_details = str(e)
        run.completed_at = datetime.utcnow()
        db.commit()
        raise


def run_audio_analysis(asset: MediaAsset, db: Session) -> MediaProcessingRun:
    run = MediaProcessingRun(asset_id=asset.id, processing_type="audio_analysis", status="RUNNING", started_at=datetime.utcnow())
    db.add(run); db.commit(); db.refresh(run)
    try:
        # find audio derivative
        deriv = db.query(MediaDerivative).filter(MediaDerivative.source_asset_id == asset.id, MediaDerivative.derivative_type == "audio_wav").first()
        if not deriv:
            r, key = run_audio_extraction(asset, db)
            deriv = db.query(MediaDerivative).filter(MediaDerivative.source_asset_id == asset.id, MediaDerivative.derivative_type == "audio_wav").first()
        path = storage.get(deriv.storage_key)
        result = aa.analyze(str(path))
        db.add(MediaAnalysis(
            asset_id=asset.id,
            analysis_type="audio_analysis",
            model_name="ffmpeg",
            model_version=None,
            structured_result=result,
            evidence_references={},
            confidence=None,
            limitations=result.get("limitations"),
        ))
        run.status = "COMPLETED"
        run.completed_at = datetime.utcnow()
        db.commit()
        return run
    except Exception as e:
        run.status = "FAILED"
        run.error_details = str(e)
        run.completed_at = datetime.utcnow()
        db.commit()
        raise


def run_full_pipeline(asset: MediaAsset, db: Session, operations: list, options: dict) -> dict:
    results = {}
    errors = {}
    status = "UPLOADED"
    # metadata
    if "metadata" in operations:
        try:
            run_metadata(asset, db)
            results["metadata"] = "COMPLETED"
        except Exception as e:
            errors["metadata"] = str(e)
    # audio extraction
    audio_key = None
    if "audio_extraction" in operations or "transcription" in operations:
        try:
            r, audio_key = run_audio_extraction(asset, db)
            results["audio_extraction"] = "COMPLETED"
        except Exception as e:
            errors["audio_extraction"] = str(e)
    # transcription
    if "transcription" in operations:
        try:
            run_transcription(asset, db, language=options.get("language", "auto"), audio_key=audio_key)
            results["transcription"] = "COMPLETED"
        except Exception as e:
            errors["transcription"] = str(e)
    # frames
    if "frame_extraction" in operations:
        try:
            run_frame_extraction(asset, db, interval=options.get("frame_interval_seconds", 5), max_frames=options.get("max_frames", 100))
            results["frame_extraction"] = "COMPLETED"
        except Exception as e:
            errors["frame_extraction"] = str(e)
    # scenes
    if "scene_detection" in operations:
        try:
            run_scene_detection(asset, db, threshold=options.get("scene_threshold", 0.3), min_scene=options.get("min_scene", 1.0))
            results["scene_detection"] = "COMPLETED"
        except Exception as e:
            errors["scene_detection"] = str(e)
    # video analysis
    if "video_analysis" in operations:
        try:
            run_video_analysis(asset, db)
            results["video_analysis"] = "COMPLETED"
        except Exception as e:
            errors["video_analysis"] = str(e)
    # audio analysis
    if "audio_analysis" in operations:
        try:
            run_audio_analysis(asset, db)
            results["audio_analysis"] = "COMPLETED"
        except Exception as e:
            errors["audio_analysis"] = str(e)
    # summary
    if "summary" in operations:
        try:
            db.add(MediaAnalysis(
                asset_id=asset.id,
                analysis_type="summary",
                model_name="creatoros",
                model_version="1.0",
                structured_result={"results": results, "errors": errors},
                evidence_references={},
                confidence=None,
                limitations="Summary of processing results.",
            ))
            db.commit()
            results["summary"] = "COMPLETED"
        except Exception as e:
            errors["summary"] = str(e)
    # final status
    if errors and results:
        asset.status = "PARTIAL_FAILURE"
    elif errors and not results:
        asset.status = "FAILED"
    else:
        asset.status = "COMPLETED"
    db.commit()
    return {"results": results, "errors": errors, "status": asset.status}
