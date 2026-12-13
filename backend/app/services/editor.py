import os
import uuid
import json
import hashlib
import subprocess
from pathlib import Path
from datetime import datetime

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.models import (
    EditingProject, Timeline, RenderJob, RenderOutput, RenderQAReport, EditingHistory,
    RenderPreset, CreativeProject, GeneratedAsset,
)
from app.models.base import new_uuid
from app.services.media_storage import storage_root

FFMPEG = "ffmpeg"


def _root():
    return storage_root()


def create_editing_project(db: Session, workspace_id: str, creative_project_id: str, name: str) -> EditingProject:
    ep = EditingProject(id=new_uuid(), creative_project_id=creative_project_id, workspace_id=workspace_id, name=name, status="DRAFT")
    db.add(ep); db.commit(); db.refresh(ep)
    return ep


def create_timeline(db: Session, ep: EditingProject, width=1920, height=1080, fps=30) -> Timeline:
    tl = Timeline(id=new_uuid(), editing_project_id=ep.id, version=1, frame_rate_numerator=fps,
                  frame_rate_denominator=1, resolution_width=width, resolution_height=height, duration=0,
                  timeline_data={"tracks": [], "transitions": [], "overlays": [], "subtitles": [], "audio_settings": []})
    db.add(tl); db.commit(); db.refresh(tl)
    # history
    db.add(EditingHistory(id=new_uuid(), editing_project_id=ep.id, timeline_version=1, change_summary="created", changed_by="boss"))
    db.commit()
    return tl


def add_track(db: Session, tl: Timeline, track_type: str, name: str = None) -> dict:
    data = tl.timeline_data or {"tracks": []}
    tid = str(uuid.uuid4())
    track = {"id": tid, "type": track_type, "name": name or track_type, "clips": [], "muted": False, "locked": False, "visible": True}
    data["tracks"].append(track)
    tl.timeline_data = data
    flag_modified(tl, "timeline_data")
    db.commit()
    return track


def add_clip(db: Session, tl: Timeline, track_id: str, asset_id: str, timeline_start: float, source_start: float = 0, source_end: float = None, duration: float = None) -> dict:
    data = tl.timeline_data or {"tracks": []}
    clip = {"id": str(uuid.uuid4()), "asset_id": asset_id, "timeline_start": timeline_start,
            "source_start": source_start, "source_end": source_end, "duration": duration, "speed": 1}
    for t in data["tracks"]:
        if t["id"] == track_id:
            t["clips"].append(clip)
    tl.timeline_data = data
    flag_modified(tl, "timeline_data")
    # update duration
    tl.duration = max(tl.duration or 0, (timeline_start or 0) + (duration or 0))
    db.commit()
    return clip


def split_clip(db: Session, tl: Timeline, clip_id: str, at: float) -> bool:
    data = tl.timeline_data or {"tracks": []}
    for t in data["tracks"]:
        for i, c in enumerate(t["clips"]):
            if c["id"] == clip_id:
                dur = c.get("duration") or (c.get("source_end", 0) - c.get("source_start", 0))
                split_point = at - c["timeline_start"]
                if split_point <= 0 or split_point >= dur:
                    return False
                # split
                c1 = dict(c)
                c2 = dict(c)
                c1["id"] = str(uuid.uuid4())
                c2["id"] = str(uuid.uuid4())
                c1["duration"] = split_point
                c1["source_end"] = c["source_start"] + split_point
                c2["timeline_start"] = c["timeline_start"] + split_point
                c2["source_start"] = c["source_start"] + split_point
                c2["duration"] = dur - split_point
                t["clips"][i:i+1] = [c1, c2]
                tl.timeline_data = data
                flag_modified(tl, "timeline_data")
                db.commit()
                return True
    return False


def duplicate_timeline(db: Session, tl: Timeline) -> Timeline:
    new_tl = Timeline(id=new_uuid(), editing_project_id=tl.editing_project_id, version=tl.version + 1,
                      frame_rate_numerator=tl.frame_rate_numerator, frame_rate_denominator=tl.frame_rate_denominator,
                      resolution_width=tl.resolution_width, resolution_height=tl.resolution_height,
                      duration=tl.duration, timeline_data=json.loads(json.dumps(tl.timeline_data)) if tl.timeline_data else None,
                      created_by="boss", created_at=datetime.utcnow())
    db.add(new_tl); db.commit(); db.refresh(new_tl)
    db.add(EditingHistory(id=new_uuid(), editing_project_id=tl.editing_project_id, timeline_version=new_tl.version, change_summary="duplicated", changed_by="boss"))
    db.commit()
    return new_tl


def _resolve_asset_path(asset_id: str, db=None) -> Path | None:
    root = _root()
    p = root / asset_id
    if p.exists():
        return p
    # try media asset
    if db is not None:
        try:
            from app.models import MediaAsset
            ma = db.query(MediaAsset).filter(MediaAsset.id == asset_id).first()
            if ma:
                p2 = root / ma.internal_storage_key
                if p2.exists():
                    return p2
        except Exception:
            pass
    # try generated asset storage_key
    if db is not None:
        try:
            from app.models import GeneratedAsset
            ga = db.query(GeneratedAsset).filter(GeneratedAsset.id == asset_id).first()
            if ga and ga.storage_key:
                p3 = root / ga.storage_key
                if p3.exists():
                    return p3
        except Exception:
            pass
    return None


def render_timeline(db: Session, ep: EditingProject, tl: Timeline, preset: str = "landscape") -> RenderJob:
    job = RenderJob(id=new_uuid(), editing_project_id=ep.id, timeline_id=tl.id, timeline_version=tl.version,
                    export_preset_id=preset, status="QUEUED", progress=0)
    db.add(job); db.commit(); db.refresh(job)
    job.status = "VALIDATING"
    job.started_at = datetime.utcnow()
    db.commit()
    try:
        data = tl.timeline_data or {}
        tracks = data.get("tracks", [])
        # collect video clips in timeline order from video tracks
        video_clips = []
        for t in tracks:
            if t.get("type") == "video":
                for c in sorted(t.get("clips", []), key=lambda x: x.get("timeline_start", 0)):
                    video_clips.append(c)
        if not video_clips:
            raise RuntimeError("no video clips")
        # build concat file
        render_dir = _root() / "renders" / str(job.id)
        render_dir.mkdir(parents=True, exist_ok=True)
        concat_file = render_dir / "concat.txt"
        with concat_file.open("w") as f:
            for c in video_clips:
                path = _resolve_asset_path(c["asset_id"], db)
                if not path or not path.exists():
                    raise RuntimeError(f"asset not found: {c['asset_id']}")
                f.write(f"file '{path.as_posix()}'\n")
                ss = c.get("source_start", 0)
                dur = c.get("duration")
                if ss:
                    f.write(f"inpoint {ss}\n")
                if dur:
                    f.write(f"duration {dur}\n")
        out_path = render_dir / "output.mp4"
        cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c:v", "libx264", "-c:a", "aac", str(out_path)]
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if out.returncode != 0 or not out_path.exists():
            raise RuntimeError(f"render failed: {out.stderr[:500]}")
        # QA
        probe = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(out_path)], capture_output=True, text=True, timeout=120)
        info = {}
        try:
            info = json.loads(probe.stdout)
        except Exception:
            info = {}
        fmt = info.get("format", {})
        duration = float(fmt.get("duration", 0)) if fmt.get("duration") else None
        size = out_path.stat().st_size
        checksum = hashlib.sha256(out_path.read_bytes()).hexdigest()
        # storage key relative
        rel = str(out_path.relative_to(_root())).replace("\\", "/")
        output = RenderOutput(id=new_uuid(), render_job_id=job.id, storage_key=rel, checksum=checksum, file_size=size, duration=duration, metadata_json=info, qa_status="PASS")
        db.add(output); db.commit(); db.refresh(output)
        # QA report basic
        db.add(RenderQAReport(id=new_uuid(), render_output_id=output.id, check_type="file_integrity", status="PASS", findings={"size": size, "duration": duration}))
        db.commit()
        job.status = "COMPLETED"
        job.progress = 100
        job.completed_at = datetime.utcnow()
        job.output_asset_id = str(output.id)
        db.commit()
        return job
    except Exception as e:
        job.status = "FAILED"
        job.error_details = str(e)
        job.completed_at = datetime.utcnow()
        db.commit()
        return job


def list_presets(db: Session, workspace_id: str):
    items = db.query(RenderPreset).filter(RenderPreset.workspace_id == workspace_id).all()
    if not items:
        # seed default
        for name, target, data in [("YouTube Landscape", "youtube", {"width": 1920, "height": 1080, "aspect": "16:9"}),
                                    ("YouTube Shorts", "shorts", {"width": 1080, "height": 1920, "aspect": "9:16"}),
                                    ("Square", "square", {"width": 1080, "height": 1080, "aspect": "1:1"})]:
            rp = RenderPreset(id=new_uuid(), workspace_id=workspace_id, preset_name=name, preset_data=data, platform_target=target, is_default="true")
            db.add(rp)
        db.commit()
        items = db.query(RenderPreset).filter(RenderPreset.workspace_id == workspace_id).all()
    return [{"id": str(p.id), "name": p.preset_name, "target": p.platform_target, "data": p.preset_data} for p in items]
