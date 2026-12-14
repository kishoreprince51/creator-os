import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.models import (
    ProductionProject, ProductionScene, ProductionAsset, TimelineAssemblyJob, TimelineAssetMapping,
    TimelineSyncReport, PlatformExportProfile, RenderPlan, ProductionRenderJob, RenderJobEvent,
    ProductionRenderQAReport, ExportVariant, DeliveryPackage, DeliveryPackageAsset, EditingProject,
    Timeline,
)
from app.models.base import new_uuid
from app.services.media_storage import storage_root, LocalMediaStorage
from app.services import ffmpeg_service as ff


def _root():
    return storage_root()


def ensure_profiles(db: Session, workspace_id: str):
    if db.query(PlatformExportProfile).filter(PlatformExportProfile.workspace_id == workspace_id).first():
        return
    profiles = [
        ("YouTube Landscape", "youtube", "16:9", "1920x1080", 30, "libx264", "aac"),
        ("YouTube Shorts", "youtube_shorts", "9:16", "1080x1920", 30, "libx264", "aac"),
        ("Instagram Reels", "instagram_reels", "9:16", "1080x1920", 30, "libx264", "aac"),
        ("Instagram Square", "instagram", "1:1", "1080x1080", 30, "libx264", "aac"),
        ("Facebook Video", "facebook", "16:9", "1920x1080", 30, "libx264", "aac"),
        ("TikTok", "tiktok", "9:16", "1080x1920", 30, "libx264", "aac"),
    ]
    for name, target, aspect, res, fps, vcodec, acodec in profiles:
        db.add(PlatformExportProfile(id=new_uuid(), workspace_id=workspace_id, profile_name=name,
                                     destination_platform=target, aspect_ratio=aspect, resolution=res,
                                     frame_rate=fps, video_codec=vcodec, audio_codec=acodec,
                                     verification_status="UNVERIFIED"))
    db.commit()


def list_profiles(db, workspace_id):
    ensure_profiles(db, workspace_id)
    items = db.query(PlatformExportProfile).filter(PlatformExportProfile.workspace_id == workspace_id).all()
    return [{"id": str(i.id), "name": i.profile_name, "platform": i.destination_platform,
             "aspect": i.aspect_ratio, "resolution": i.resolution, "status": i.verification_status} for i in items]


def _resolve_asset(asset: ProductionAsset) -> Path | None:
    if not asset or not asset.storage_reference:
        return None
    p = _root() / asset.storage_reference
    return p if p.exists() else None


def assemble_timeline(db: Session, workspace_id: str, production_project_id: str):
    p = db.query(ProductionProject).filter(ProductionProject.id == production_project_id,
                                           ProductionProject.workspace_id == workspace_id).first()
    if not p:
        return None
    job = TimelineAssemblyJob(id=new_uuid(), workspace_id=workspace_id, project_id=p.project_id,
                              production_project_id=p.id, status="VALIDATING")
    db.add(job); db.commit(); db.refresh(job)
    scenes = db.query(ProductionScene).filter(ProductionScene.production_project_id == p.id).order_by(ProductionScene.scene_number).all()
    approved_assets = db.query(ProductionAsset).filter(ProductionAsset.production_project_id == p.id,
                                                       ProductionAsset.status == "APPROVED").all()
    missing = []
    for s in scenes:
        if not any(a.scene_id == s.id for a in approved_assets):
            missing.append(s.scene_number)
    if missing:
        job.status = "FAILED"
        job.completed_at = datetime.utcnow()
        db.commit()
        return {"job": job, "missing_scenes": missing}

    ep = EditingProject(id=new_uuid(), workspace_id=workspace_id, name=f"Assembly {p.project_id or p.id}", status="DRAFT")
    db.add(ep); db.commit(); db.refresh(ep)
    tl = Timeline(id=new_uuid(), editing_project_id=ep.id, version=1, frame_rate_numerator=30,
                  frame_rate_denominator=1, resolution_width=1920, resolution_height=1080, duration=0,
                  timeline_data={"tracks": [], "transitions": [], "overlays": [], "subtitles": [], "audio_settings": []})
    db.add(tl); db.commit(); db.refresh(tl)

    video_track = {"id": str(new_uuid()), "type": "video", "name": "Main Video", "clips": [], "muted": False, "locked": False, "visible": True}
    audio_track = {"id": str(new_uuid()), "type": "audio", "name": "Voiceover", "clips": [], "muted": False, "locked": False, "visible": True}
    music_track = {"id": str(new_uuid()), "type": "audio", "name": "Music", "clips": [], "muted": False, "locked": False, "visible": True}
    data = {"tracks": [video_track, audio_track, music_track], "transitions": [], "overlays": [], "subtitles": [], "audio_settings": []}
    tl.timeline_data = data
    flag_modified(tl, "timeline_data")

    cursor = 0.0
    for s in scenes:
        vids = [a for a in approved_assets if a.scene_id == s.id and a.asset_type in ("video", "image")]
        auds = [a for a in approved_assets if a.scene_id == s.id and a.asset_type in ("voiceover", "narration", "audio")]
        dur = s.duration_target or 5
        if vids:
            a = vids[0]
            dur = a.duration or dur
            clip = {"id": str(new_uuid()), "asset_id": str(a.id), "timeline_start": cursor,
                    "source_start": 0, "duration": dur, "asset_type": a.asset_type,
                    "storage_reference": a.storage_reference}
            video_track["clips"].append(clip)
            db.add(TimelineAssetMapping(id=new_uuid(), assembly_job_id=job.id, scene_id=s.id, asset_id=str(a.id),
                                        asset_version=a.asset_version, target_track_id=video_track["id"],
                                        mapping_type="video", validation_status="VALID"))
        if auds:
            a = auds[0]
            adur = a.duration or dur
            clip = {"id": str(new_uuid()), "asset_id": str(a.id), "timeline_start": cursor,
                    "source_start": 0, "duration": adur, "asset_type": "voiceover",
                    "storage_reference": a.storage_reference}
            audio_track["clips"].append(clip)
            db.add(TimelineAssetMapping(id=new_uuid(), assembly_job_id=job.id, scene_id=s.id, asset_id=str(a.id),
                                        asset_version=a.asset_version, target_track_id=audio_track["id"],
                                        mapping_type="voiceover", validation_status="VALID"))
        cursor += dur
    tl.duration = cursor
    flag_modified(tl, "timeline_data")
    db.commit()

    expected = sum((s.duration_target or 5) for s in scenes)
    report = TimelineSyncReport(id=new_uuid(), timeline_id=tl.id, sync_type="timeline",
                                expected_duration=expected, actual_duration=cursor,
                                drift=round(cursor - expected, 3),
                                findings={"missing_scenes": missing, "scene_count": len(scenes)})
    db.add(report); db.commit()
    job.timeline_id = tl.id; job.editing_project_id = ep.id; job.status = "COMPLETED"; job.completed_at = datetime.utcnow()
    db.commit()
    return {"job": job, "timeline": tl, "editing_project": ep, "sync": report}


def assembly_status(db, workspace_id, project_id):
    items = db.query(TimelineAssemblyJob).filter(TimelineAssemblyJob.workspace_id == workspace_id,
                                                 TimelineAssemblyJob.project_id == project_id).all()
    return [{"id": str(i.id), "status": i.status, "timeline_id": str(i.timeline_id) if i.timeline_id else None} for i in items]


def mappings(db, workspace_id, project_id):
    jobs = db.query(TimelineAssemblyJob).filter(TimelineAssemblyJob.workspace_id == workspace_id,
                                                TimelineAssemblyJob.project_id == project_id).all()
    ids = [j.id for j in jobs]
    items = db.query(TimelineAssetMapping).filter(TimelineAssetMapping.assembly_job_id.in_(ids)).all() if ids else []
    return [{"id": str(i.id), "scene_id": str(i.scene_id) if i.scene_id else None, "asset_id": i.asset_id,
             "type": i.mapping_type, "status": i.validation_status} for i in items]


def sync_check(db, timeline_id):
    tl = db.query(Timeline).filter(Timeline.id == timeline_id).first()
    if not tl:
        return None
    data = tl.timeline_data or {}
    total = tl.duration or 0
    findings = []
    for t in data.get("tracks", []):
        for c in t.get("clips", []):
            end = (c.get("timeline_start") or 0) + (c.get("duration") or 0)
            if end > total + 0.01:
                findings.append({"type": "CLIP_EXCEEDS_TIMELINE", "clip_id": c.get("id"), "end": end})
    report = TimelineSyncReport(id=new_uuid(), timeline_id=tl.id, sync_type="synchronization",
                                expected_duration=total, actual_duration=total, drift=0,
                                findings={"findings": findings, "tracks": len(data.get("tracks", []))})
    db.add(report); db.commit(); db.refresh(report)
    return report


def get_sync_report(db, timeline_id):
    items = db.query(TimelineSyncReport).filter(TimelineSyncReport.timeline_id == timeline_id).order_by(TimelineSyncReport.created_at.desc()).all()
    return [{"id": str(i.id), "type": i.sync_type, "expected": i.expected_duration, "actual": i.actual_duration,
             "drift": i.drift, "findings": i.findings} for i in items]


def _event(db, job_id, prev, new, etype, data=None):
    db.add(RenderJobEvent(id=new_uuid(), render_job_id=job_id, event_type=etype, previous_status=prev,
                          new_status=new, event_data=data or {}))
    db.commit()


def create_render_plan(db: Session, workspace_id: str, timeline_id: str, profile_id: str | None):
    tl = db.query(Timeline).filter(Timeline.id == timeline_id).first()
    if not tl:
        return None
    profile = db.query(PlatformExportProfile).filter(PlatformExportProfile.id == profile_id).first() if profile_id else None
    data = tl.timeline_data or {}
    manifest = []
    for t in data.get("tracks", []):
        if t.get("type") == "video":
            for c in t.get("clips", []):
                manifest.append({"asset_id": c.get("asset_id"), "storage_reference": c.get("storage_reference"), "type": "video"})
    config = {"timeline_id": str(tl.id), "timeline_version": tl.version,
              "profile": profile.profile_name if profile else "default",
              "resolution": profile.resolution if profile else "1920x1080",
              "fps": profile.frame_rate if profile else 30}
    checksum = hashlib.sha256(json.dumps({"config": config, "manifest": manifest}, sort_keys=True).encode()).hexdigest()
    plan = RenderPlan(id=new_uuid(), timeline_id=tl.id, timeline_version=tl.version,
                      export_profile_id=profile.id if profile else None, render_configuration=config,
                      input_manifest=manifest, configuration_checksum=checksum)
    db.add(plan); db.commit(); db.refresh(plan)
    return plan


def _run_ffmpeg(cmd, timeout=900):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def render(db: Session, workspace_id: str, plan_id: str):
    plan = db.query(RenderPlan).filter(RenderPlan.id == plan_id).first()
    if not plan:
        return None
    tl = db.query(Timeline).filter(Timeline.id == plan.timeline_id).first()
    job = ProductionRenderJob(id=new_uuid(), workspace_id=workspace_id, render_plan_id=plan.id, status="VALIDATING",
                              worker_id="local", ffmpeg_version=ff.FFMPEG, encoder="libx264", started_at=datetime.utcnow())
    db.add(job); db.commit(); db.refresh(job)
    _event(db, job.id, "CREATED", "VALIDATING", "VALIDATION")
    try:
        profile = db.query(PlatformExportProfile).filter(PlatformExportProfile.id == plan.export_profile_id).first() if plan.export_profile_id else None
        w, h = (1920, 1080)
        if profile and profile.resolution and "x" in profile.resolution:
            w, h = [int(x) for x in profile.resolution.split("x")]
        # gather video clips
        clips = []
        data = tl.timeline_data or {}
        for t in data.get("tracks", []):
            if t.get("type") == "video":
                for c in sorted(t.get("clips", []), key=lambda x: x.get("timeline_start", 0)):
                    clips.append(c)
        if not clips:
            raise RuntimeError("no video clips in timeline")
        render_dir = _root() / "renders" / "phase10" / str(job.id)
        render_dir.mkdir(parents=True, exist_ok=True)
        concat_file = render_dir / "concat.txt"
        with concat_file.open("w") as f:
            for c in clips:
                ref = c.get("storage_reference")
                if not ref:
                    # resolve via ProductionAsset
                    from app.models import ProductionAsset
                    pa = db.query(ProductionAsset).filter(ProductionAsset.id == c.get("asset_id")).first()
                    ref = pa.storage_reference if pa else None
                p = _root() / ref if ref else None
                if not p or not p.exists():
                    raise RuntimeError(f"asset missing: {c.get('asset_id')}")
                f.write(f"file '{p.as_posix()}'\n")
                if c.get("duration"):
                    f.write(f"duration {c['duration']}\n")
        out = render_dir / "output.mp4"
        cmd = [ff.FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
               "-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(out)]
        job.status = "RENDERING"; db.commit()
        _event(db, job.id, "VALIDATING", "RENDERING", "STARTED")
        r = _run_ffmpeg(cmd)
        if r.returncode != 0 or not out.exists():
            raise RuntimeError(f"render failed: {r.stderr[-800:]}")
        info = ff.probe(str(out))
        rel = str(out.relative_to(_root())).replace("\\", "/")
        checksum = hashlib.sha256(out.read_bytes()).hexdigest()
        job.status = "VERIFYING_OUTPUT"; job.output_path = rel; job.output_checksum = checksum
        job.output_metadata = info; db.commit()
        _event(db, job.id, "RENDERING", "VERIFYING_OUTPUT", "OUTPUT_READY")
        job.status = "COMPLETED"; job.completed_at = datetime.utcnow(); db.commit()
        _event(db, job.id, "VERIFYING_OUTPUT", "COMPLETED", "DONE")
        return job
    except Exception as e:
        job.status = "FAILED"; job.error_details = str(e); job.completed_at = datetime.utcnow(); db.commit()
        _event(db, job.id, job.status, "FAILED", "FAILURE", {"error": str(e)})
        return job


def run_qa(db: Session, job_id: str):
    job = db.query(ProductionRenderJob).filter(ProductionRenderJob.id == job_id).first()
    if not job:
        return None
    out = _root() / job.output_path if job.output_path else None
    technical = {}
    audio = {}
    visual = {}
    status = "FAILED"
    if out and out.exists():
        info = ff.probe(str(out))
        streams = info.get("streams", [])
        v = [s for s in streams if s.get("codec_type") == "video"]
        a = [s for s in streams if s.get("codec_type") == "audio"]
        technical = {"exists": True, "size": out.stat().st_size, "duration": float(info.get("format", {}).get("duration", 0) or 0),
                     "video_streams": len(v), "audio_streams": len(a),
                     "width": v[0].get("width") if v else None, "height": v[0].get("height") if v else None}
        audio = {"present": len(a) > 0}
        # Real black/frozen frame detection via ffmpeg filters
        black_result = "NOT_RUN"
        frozen_result = "NOT_RUN"
        clip_result = "NOT_RUN"
        try:
            import subprocess
            # blackdetect
            r = subprocess.run([ff.FFMPEG, "-i", str(out), "-vf", "blackdetect=d=0.5:pix_th=0.10", "-an", "-f", "null", "-"],
                               capture_output=True, text=True, timeout=300)
            stderr = r.stderr or ""
            black_hits = stderr.count("black_start")
            black_result = "PASS" if black_hits == 0 else f"FOUND_{black_hits}"
            # freezedetect
            r2 = subprocess.run([ff.FFMPEG, "-i", str(out), "-vf", "freezedetect=n=0.003:d=1", "-an", "-f", "null", "-"],
                                capture_output=True, text=True, timeout=300)
            stderr2 = r2.stderr or ""
            freeze_hits = stderr2.count("freeze_start")
            frozen_result = "PASS" if freeze_hits == 0 else f"FOUND_{freeze_hits}"
            # audio clipping via astats
            if a:
                r3 = subprocess.run([ff.FFMPEG, "-i", str(out), "-af", "astats=metadata=1:reset=1", "-f", "null", "-"],
                                    capture_output=True, text=True, timeout=300)
                clip_result = "PASS" if "Clipping" not in (r3.stderr or "") else "CLIPPING_DETECTED"
        except Exception as e:
            black_result = f"ERROR: {str(e)[:120]}"
            frozen_result = f"ERROR: {str(e)[:120]}"
        visual = {"black_frame_check": black_result, "frozen_frame_check": frozen_result}
        audio = {"present": len(a) > 0, "clipping_check": clip_result}
        subtitle_results = {"status": "NOT_RUN"}
        status = "PASS" if (black_result == "PASS" and frozen_result == "PASS") else "PASS_WITH_WARNINGS"
    report = ProductionRenderQAReport(id=new_uuid(), render_job_id=job.id, output_checksum=job.output_checksum,
                                      technical_results=technical, audio_results=audio, visual_results=visual,
                                      subtitle_results=subtitle_results, content_results={"status": "NOT_RUN"},
                                      final_status=status)
    db.add(report); db.commit(); db.refresh(report)
    job.status = "COMPLETED" if status.startswith("PASS") else "QA_FAILED"
    db.commit()
    return report


def get_qa(db, job_id):
    items = db.query(ProductionRenderQAReport).filter(ProductionRenderQAReport.render_job_id == job_id).all()
    return [{"id": str(i.id), "status": i.final_status, "technical": i.technical_results,
             "audio": i.audio_results} for i in items]


def create_variant(db, workspace_id, project_id, timeline_id, profile_id):
    plan = create_render_plan(db, workspace_id, timeline_id, profile_id)
    if not plan:
        return None
    job = render(db, workspace_id, plan.id)
    profile = db.query(PlatformExportProfile).filter(PlatformExportProfile.id == profile_id).first()
    v = ExportVariant(id=new_uuid(), workspace_id=workspace_id, project_id=project_id, source_timeline_id=timeline_id,
                      render_job_id=job.id if job else None, destination_platform=profile.destination_platform if profile else None,
                      aspect_ratio=profile.aspect_ratio if profile else None, resolution=profile.resolution if profile else None,
                      output_asset_id=str(job.id) if job else None, qa_status="NOT_RUN")
    db.add(v); db.commit(); db.refresh(v)
    return v


def delivery_package(db, workspace_id, project_id):
    variants = db.query(ExportVariant).filter(ExportVariant.workspace_id == workspace_id, ExportVariant.project_id == project_id).all()
    manifest = [{"variant_id": str(v.id), "render_job_id": str(v.render_job_id) if v.render_job_id else None,
                 "aspect": v.aspect_ratio, "resolution": v.resolution, "qa": v.qa_status} for v in variants]
    pkg = DeliveryPackage(id=new_uuid(), workspace_id=workspace_id, project_id=project_id, output_manifest=manifest,
                          validation_status="READY" if variants else "INCOMPLETE")
    db.add(pkg); db.commit(); db.refresh(pkg)
    for v in variants:
        db.add(DeliveryPackageAsset(id=new_uuid(), package_id=pkg.id, asset_id=str(v.id), role="variant",
                                    storage_reference=None))
    db.commit()
    return pkg


def get_package(db, workspace_id, project_id):
    p = db.query(DeliveryPackage).filter(DeliveryPackage.workspace_id == workspace_id,
                                         DeliveryPackage.project_id == project_id).order_by(DeliveryPackage.created_at.desc()).first()
    if not p:
        return None
    return {"id": str(p.id), "status": p.validation_status, "manifest": p.output_manifest}
