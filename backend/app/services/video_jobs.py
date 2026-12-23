"""Video Orchestrator: durable video jobs for faceless, text-to-video and image-to-video.

VideoOrchestrator (job lifecycle + recovery) coordinates:
- TextToVideoService / ImageToVideoService (provider scene generation + assembly)
- FacelessVideoService (script, visuals, audio, subtitles, FFmpeg render, thumbnail)
- VideoQualityService (video_quality.analyze_video)
- VideoCostEstimator (video_providers estimate + approval/spending gate)
- Agent hooks (Researcher optional brief, Video Creator script/storyboard plan)
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import threading
import textwrap
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.models import Approval, MediaAsset, VideoJob
from app.models.base import new_uuid
from app.services import video_providers
from app.services import video_quality
from app.services.ffmpeg_skill_adapter import ffmpeg_skill
from app.services.media_storage import storage_root
from app.services.speech_adapter import speech_adapter

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"

_ACTIVE_LOCK = threading.Lock()
_ACTIVE_JOBS: Dict[str, str] = {}   # job_id -> "running"
_PROCS: Dict[str, subprocess.Popen] = {}

ASPECTS = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350)}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def _now() -> datetime:
    return datetime.utcnow()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _rel(path: Path) -> str:
    return path.resolve().relative_to(storage_root().resolve()).as_posix()


def _run(cmd: List[str], timeout: int = 300, cwd: Optional[Path] = None) -> Dict[str, Any]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=str(cwd) if cwd else None)
        return {"code": r.returncode, "stdout": r.stdout, "stderr": r.stderr}
    except Exception as exc:
        return {"code": -1, "stdout": "", "stderr": str(exc)[:400]}


def _cmd_with_cancel(job_id: str, cmd: List[str], timeout: int = 300, cwd: Optional[Path] = None,
                     is_cancelled=None) -> Dict[str, Any]:
    """Run FFmpeg while tracking the process so cancellation can stop it."""
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                cwd=str(cwd) if cwd else None)
        _PROCS[job_id] = proc
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            return {"code": -2, "stdout": "", "stderr": "ffmpeg timed out"}
        finally:
            _PROCS.pop(job_id, None)
        return {"code": proc.returncode, "stdout": out or "", "stderr": err or ""}
    except Exception as exc:
        return {"code": -1, "stdout": "", "stderr": str(exc)[:400]}


def resolve_dimensions(parameters: Dict[str, Any]) -> Tuple[int, int]:
    w = parameters.get("width")
    h = parameters.get("height")
    if w and h:
        return int(w), int(h)
    aspect = parameters.get("aspect_ratio") or "9:16"
    return ASPECTS.get(aspect, (1080, 1920))


def log_job(db: Session, job: VideoJob, message: str) -> None:
    logs = list(job.logs or [])
    logs.append({"at": _now().isoformat(), "message": message[:500]})
    job.logs = logs[-200:]
    flag_modified(job, "logs")
    job.updated_at = _now()
    db.commit()


def set_progress(db: Session, job: VideoJob, progress: int, stage: str) -> None:
    job.progress = max(job.progress or 0, min(100, int(progress)))
    job.stage = stage
    job.updated_at = _now()
    log_job(db, job, f"stage={stage} progress={job.progress}")


def _cancelled(db: Session, job_id: str) -> bool:
    db.expire_all()
    j = db.query(VideoJob).filter(VideoJob.id == job_id).first()
    if j and j.cancel_requested:
        return True
    return False


# ---------------------------------------------------------------------------
# Hardware info + cost estimation
# ---------------------------------------------------------------------------
def hardware_report() -> Dict[str, Any]:
    from app.services.hardware import detect_all
    info = detect_all()
    mem = info.get("memory") or {}
    gpu = info.get("gpu") or {}
    vram_gb = []
    for g in gpu.get("gpus", []) or []:
        raw = str(g.get("memory_total", "0"))
        try:
            vram_gb.append(round(float(raw.split()[0]) / 1024.0, 1))
        except Exception:
            pass
    max_vram = max(vram_gb) if vram_gb else 0.0
    total_ram = mem.get("total_bytes")
    total_ram_gb = round(total_ram / 1e9, 1) if isinstance(total_ram, (int, float)) else None
    notes = []
    if max_vram and max_vram < 8:
        notes.append(f"GPU VRAM is {max_vram} GB. Local generative video models (typically 8-24 GB+) will not run reliably; use CPU/FFmpeg faceless workflow or optional cloud provider.")
    if total_ram_gb and total_ram_gb < 8:
        notes.append(f"System RAM is {total_ram_gb} GB. Keep concurrency at 1 for FFmpeg renders.")
    return {
        "cpu": info.get("cpu"), "memory": mem, "memory_total_gb": total_ram_gb,
        "gpu": gpu, "max_vram_gb": max_vram, "cuda": info.get("cuda"),
        "ffmpeg": info.get("ffmpeg"), "disk": info.get("disk"),
        "recommended_max_concurrent_jobs": int(os.getenv("VIDEO_MAX_CONCURRENT_JOBS", "1")),
        "local_generative_video_recommended": bool(max_vram >= 8 and (total_ram_gb or 0) >= 16),
        "notes": notes,
    }


def estimate(provider_name: str, workflow_type: str, duration_seconds: float) -> Dict[str, Any]:
    provider = video_providers.get_provider(provider_name)
    if not provider:
        return {"ok": False, "error": f"Unknown provider {provider_name}"}
    if workflow_type not in provider.modes:
        return {"ok": False, "error": f"Provider {provider_name} does not support {workflow_type}"}
    est = provider.estimate_cost(workflow_type, duration_seconds)
    limit = float(os.getenv("VIDEO_SPENDING_LIMIT_USD", "0") or 0)
    approval_required = provider.type == "cloud"
    limit_ok = True
    if approval_required:
        if not est.get("known") or est.get("estimated_cost") is None:
            limit_ok = False
        elif float(est["estimated_cost"]) > limit:
            limit_ok = False
    return {
        "ok": True, "provider": provider_name, "type": provider.type, "workflow_type": workflow_type,
        "duration_seconds": duration_seconds, **est, "approval_required": approval_required,
        "spending_limit_usd": limit, "within_spending_limit": limit_ok,
        "configured": provider.configured(workflow_type),
        "failure_reason": provider.failure_reason(workflow_type),
    }


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------
def _validate_image_asset(db: Session, workspace_id: str, asset_id: str) -> Tuple[Optional[MediaAsset], Optional[str]]:
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        return None, "Image asset not found in this workspace"
    if asset.status == "DELETED":
        return None, "Image asset is deleted"
    if asset.media_type != "image":
        return None, "Asset is not an image"
    path = storage_root() / asset.internal_storage_key
    ext = path.suffix.lower()
    if ext not in IMAGE_EXTS:
        return None, f"Unsupported image format {ext}. Supported: PNG, JPEG, WebP."
    if not path.exists():
        return None, "Image file is missing from storage"
    try:
        from PIL import Image
        with Image.open(path) as im:
            im.verify()
    except Exception as exc:
        return None, f"Image cannot be decoded: {str(exc)[:120]}"
    return asset, None


def _validate_audio_asset(db: Session, workspace_id: str, asset_id: str) -> Tuple[Optional[MediaAsset], Optional[str]]:
    asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id).first()
    if not asset:
        return None, "Audio asset not found in this workspace"
    if asset.status == "DELETED" or asset.media_type != "audio":
        return None, "Asset is not a usable audio file"
    if not (storage_root() / asset.internal_storage_key).exists():
        return None, "Audio file is missing from storage"
    return asset, None


def _probe_duration(path: Path) -> float:
    r = _run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)], timeout=30)
    if r["code"] != 0:
        return 0.0
    try:
        return float(json.loads(r["stdout"]).get("format", {}).get("duration") or 0.0)
    except Exception:
        return 0.0


# ---------------------------------------------------------------------------
# Faceless video service
# ---------------------------------------------------------------------------
def _build_narration(prompt: Optional[str], script: Optional[str]) -> Tuple[str, str]:
    """Return (method, narration). Uses an installed local LLM only when explicitly enabled."""
    if script and script.strip():
        return "user_script", script.strip()[:4000]
    topic = (prompt or "an interesting topic").strip()[:160]
    if os.getenv("AUTOMATION_LLM_SCRIPT", "false").lower() in ("1", "true", "yes"):
        try:
            from app.services import llm_service
            health = llm_service.health_check()
            if health.get("available") and health.get("model_installed", True):
                data = llm_service.generate_json(
                    "Write a short faceless video script. Return JSON with keys title and narration. "
                    "Do not invent statistics. Topic: " + topic, max_tokens=500)
                narration = str(data.get("narration") or "").strip()
                if narration:
                    return "local_llm", narration[:2500]
        except Exception:
            pass
    return "local_template", (
        f"{topic}. This short video introduces the idea in simple steps. "
        f"First, we explain what it is. Next, we look at why it matters. "
        f"Finally, we share one practical action you can try today. "
        f"Use this as a starting point and check details with your own sources."
    )


def _fit_image_to_card(src: Path, dst: Path, w: int, h: int) -> bool:
    """Resize/crop a real image to the target frame with PIL."""
    try:
        from PIL import Image, ImageOps
        with Image.open(src) as im:
            im = im.convert("RGB")
            fitted = ImageOps.fit(im, (w, h), method=Image.Resampling.LANCZOS)
            fitted.save(dst, format="PNG")
        return True
    except Exception:
        return False


def _make_card(path: Path, title: str, body: str, index: int, total: int, w: int, h: int) -> bool:
    try:
        from PIL import Image, ImageDraw, ImageFont
        img = Image.new("RGB", (w, h), (15, 23, 42))
        draw = ImageDraw.Draw(img)
        for y in range(h):
            shade = 12 + int(28 * y / h)
            draw.line([(0, y), (w, y)], fill=(shade, 22 + int(18 * y / h), 46 + int(28 * y / h)))
        font_path = None
        for cand in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf"):
            if Path(cand).exists():
                font_path = cand
                break
        scale = min(w / 1080.0, h / 1920.0)
        def font(sz):
            try:
                return ImageFont.truetype(font_path, max(16, int(sz * scale))) if font_path else ImageFont.load_default()
            except Exception:
                return ImageFont.load_default()
        tf, bf, sf = font(76), font(48), font(32)
        margin = int(w * 0.09)
        y = int(h * 0.16)
        wrap_title = max(10, int(w / (76 * scale * 0.62)))
        for line in textwrap.wrap(title or "Video", width=wrap_title)[:4]:
            draw.text((margin, y), line, font=tf, fill=(255, 255, 255))
            y += int(92 * scale)
        y += int(50 * scale)
        wrap_body = max(12, int(w / (48 * scale * 0.58)))
        for line in textwrap.wrap(body or "", width=wrap_body)[:10]:
            draw.text((margin, y), line, font=bf, fill=(226, 232, 240))
            y += int(68 * scale)
        draw.text((margin, h - int(130 * scale)), f"{index + 1}/{total}", font=sf, fill=(148, 163, 184))
        img.save(path)
        return True
    except Exception:
        return False


def _split_scenes(narration: str, count: int) -> List[str]:
    srt = speech_adapter.srt_from_script(narration, 10.0, max_chars=max(40, int(len(narration) / max(1, count))))
    segments = srt.get("segments") or []
    texts = [s["text"] for s in segments if s.get("text")]
    if not texts:
        texts = [narration[:400]]
    if count <= 1:
        return [" ".join(texts)]
    # Distribute segment texts into `count` scene texts of similar length.
    total_words = sum(len(t.split()) for t in texts)
    target = max(1, total_words // count)
    out, cur, words = [], [], 0
    for t in texts:
        w = len(t.split())
        if words + w > target and cur and len(out) < count - 1:
            out.append(" ".join(cur))
            cur, words = [], 0
        cur.append(t)
        words += w
    if cur:
        out.append(" ".join(cur))
    while len(out) < count:
        out.append("")
    return out[:count]


def _render_faceless(db: Session, job: VideoJob, provider: video_providers.VideoProvider) -> None:
    params = job.parameters or {}
    w, h = resolve_dimensions(params)
    root = storage_root().resolve()
    work = root / "work" / f"ve_{str(job.id)[:8]}"
    if work.exists():
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)

    set_progress(db, job, 8, "script")
    method, narration = _build_narration(job.prompt, params.get("script"))
    log_job(db, job, f"script method={method} chars={len(narration)}")

    inputs = job.input_assets or []
    by_role: Dict[str, List[str]] = {}
    for item in inputs:
        if isinstance(item, dict) and item.get("role") and item.get("asset_id"):
            by_role.setdefault(item["role"], []).append(item["asset_id"])

    voice_asset = None
    music_asset = None
    if by_role.get("voiceover"):
        voice_asset, err = _validate_audio_asset(db, str(job.workspace_id), by_role["voiceover"][0])
        if err:
            raise RuntimeError(f"Voiceover validation failed: {err}")
    if by_role.get("music"):
        music_asset, err = _validate_audio_asset(db, str(job.workspace_id), by_role["music"][0])
        if err:
            raise RuntimeError(f"Music validation failed: {err}")

    # Duration: real voiceover length wins so audio and visuals are synchronized.
    if voice_asset is not None:
        vpath = root / voice_asset.internal_storage_key
        duration = _probe_duration(vpath)
        if duration <= 0.2:
            raise RuntimeError("Voiceover audio has no valid duration")
    else:
        duration = float(params.get("duration") or 12)
        vpath = None
    duration = max(3.0, min(600.0, duration))

    # Visuals: uploaded image assets (ordered) or locally drawn cards.
    image_ids = params.get("scene_images") or by_role.get("image") or []
    scene_count = int(params.get("scene_count") or 0)
    if image_ids:
        scene_count = len(image_ids) if not scene_count or scene_count <= 0 else min(len(image_ids), scene_count)
        image_ids = image_ids[:scene_count]
    else:
        scene_count = int(params.get("scene_count") or 4)
        scene_count = max(1, min(12, scene_count))
    order = params.get("scene_order")
    if isinstance(order, list) and order:
        try:
            order_idx = [int(i) for i in order]
            if sorted(order_idx) == list(range(len(order_idx))):
                if image_ids and len(order_idx) == len(image_ids):
                    image_ids = [image_ids[i] for i in order_idx]
        except Exception:
            pass

    scene_texts = _split_scenes(narration, scene_count if not image_ids else len(image_ids))
    # Use user-provided per-scene captions when present.
    if isinstance(params.get("scene_texts"), list) and params["scene_texts"]:
        scene_texts = [str(x) for x in params["scene_texts"]][:scene_count]
        while len(scene_texts) < scene_count:
            scene_texts.append("")
    set_progress(db, job, 25, "visuals")

    scene_duration = duration / max(1, len(scene_texts))
    scene_files: List[Path] = []
    plan = []
    for i, text in enumerate(scene_texts):
        dst = work / f"scene_{i:03d}.png"
        source_ref = None
        if image_ids and i < len(image_ids):
            asset, err = _validate_image_asset(db, str(job.workspace_id), image_ids[i])
            if err:
                raise RuntimeError(f"Scene {i + 1} image invalid: {err}")
            src_path = root / asset.internal_storage_key
            if not _fit_image_to_card(src_path, dst, w, h):
                raise RuntimeError(f"Could not process scene {i + 1} image")
            source_ref = {"asset_id": str(asset.id), "filename": asset.original_filename}
        else:
            title = " ".join(text.split()[:5]) or (job.prompt or "Video")[:40]
            if not _make_card(dst, title, text, i, len(scene_texts), w, h):
                raise RuntimeError(f"Could not render scene card {i + 1}")
        scene_files.append(dst)
        plan.append({"index": i, "text": text, "duration": round(scene_duration, 3),
                     "source": source_ref or {"type": "generated_card"}, "file": _rel(dst)})
    job.scene_plan = plan
    flag_modified(job, "scene_plan")
    job.scene_outputs = [{"index": p["index"], "file": p["file"], "source": p["source"]} for p in plan]
    db.commit()
    if _cancelled(db, str(job.id)):
        raise video_providers.ProviderCancelled("Cancelled during visuals")

    set_progress(db, job, 48, "audio")
    # Build narration track: uploaded voiceover, otherwise a real silent track of matching length.
    voice_wav = work / "voice.wav"
    if vpath is not None:
        r = _run([FFMPEG, "-y", "-i", str(vpath), "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", str(voice_wav)], 120)
        if r["code"] != 0 or not voice_wav.exists():
            raise RuntimeError(f"Voiceover audio conversion failed: {r['stderr'][-200:]}")
    elif music_asset is None:
        r = _run([FFMPEG, "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", str(duration),
                  "-c:a", "pcm_s16le", str(voice_wav)], 120)
        if r["code"] != 0 or not voice_wav.exists():
            raise RuntimeError(f"Silent audio generation failed: {r['stderr'][-200:]}")
    audio_final = work / "audio.wav"
    if voice_wav.exists() and music_asset is not None:
        mpath = root / music_asset.internal_storage_key
        vol = str(params.get("music_volume") if params.get("music_volume") is not None else 0.18)
        r = _run([FFMPEG, "-y", "-i", str(voice_wav), "-stream_loop", "-1", "-i", str(mpath),
                  "-filter_complex", f"[0:a]aresample=44100[v];[1:a]aresample=44100,volume={vol}[m];[v][m]amix=inputs=2:duration=first:dropout_transition=0[a]",
                  "-map", "[a]", "-t", f"{duration:.3f}", "-c:a", "pcm_s16le", str(audio_final)], 180)
        if r["code"] != 0 or not audio_final.exists():
            raise RuntimeError(f"Audio mix failed: {r['stderr'][-250:]}")
    elif music_asset is not None:
        mpath = root / music_asset.internal_storage_key
        vol = str(params.get("music_volume") if params.get("music_volume") is not None else 0.5)
        r = _run([FFMPEG, "-y", "-stream_loop", "-1", "-i", str(mpath), "-t", f"{duration:.3f}",
                  "-af", f"volume={vol},aresample=44100", "-c:a", "pcm_s16le", str(audio_final)], 180)
        if r["code"] != 0 or not audio_final.exists():
            raise RuntimeError(f"Music audio build failed: {r['stderr'][-250:]}")
    else:
        audio_final = voice_wav
    if _cancelled(db, str(job.id)):
        raise video_providers.ProviderCancelled("Cancelled during audio")

    set_progress(db, job, 60, "subtitles")
    srt_path = None
    if params.get("subtitles", True):
        srt_info = speech_adapter.srt_from_script(narration, duration, max_chars=int(params.get("subtitle_chars") or 80))
        if srt_info.get("status") != "OK":
            raise RuntimeError(f"Subtitle generation failed: {srt_info.get('error')}")
        srt_file = work / "captions.srt"
        srt_file.write_text(srt_info["srt"], encoding="utf-8")
        srt_path = srt_file
        log_job(db, job, f"subtitles method={srt_info.get('method')} segments={len(srt_info.get('segments', []))}")

    set_progress(db, job, 72, "editing")
    transition = str(params.get("transition") or "cut").lower()
    pre = work / "pre.mp4"
    if transition in ("fade", "dissolve", "wipe") and len(scene_files) > 1:
        # xfade chain on looped still images.
        fd = min(0.5, max(0.15, scene_duration * 0.2))
        cmd = [FFMPEG, "-y"]
        for sf in scene_files:
            cmd += ["-loop", "1", "-t", f"{scene_duration + fd:.3f}", "-i", str(sf)]
        cmd += ["-i", str(audio_final)]
        n = len(scene_files)
        parts = [f"[{i}:v]scale={w}:{h},setsar=1,fps=30,format=yuv420p[v{i}]" for i in range(n)]
        last = "v0"
        offset = 0.0
        trans = "fade" if transition != "wipe" else "wipeleft"
        for i in range(1, n):
            offset = round(i * scene_duration, 3)
            out_label = f"x{i}"
            parts.append(f"[{last}][v{i}]xfade=transition={trans}:duration={fd:.3f}:offset={offset}[{out_label}]")
            last = out_label
        fc = ";".join(parts) + f";[{n}:a]aresample=44100[a]"
        cmd += ["-filter_complex", fc, "-map", f"[{last}]", "-map", "[a]", "-t", f"{duration:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(pre)]
        r = _cmd_with_cancel(str(job.id), cmd, 300)
        if r["code"] != 0 or not pre.exists():
            raise RuntimeError(f"Render with transition failed: {r['stderr'][-300:]}")
    else:
        lines = []
        for i, sf in enumerate(scene_files):
            lines.append(f"file '{sf.name}'")
            lines.append(f"duration {scene_duration:.3f}")
        lines.append(f"file '{scene_files[-1].name}'")
        (work / "scenes.txt").write_text("\n".join(lines), encoding="utf-8")
        cmd = [FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", "scenes.txt", "-i", str(audio_final),
               "-vf", f"scale={w}:{h},format=yuv420p", "-r", "30", "-c:v", "libx264", "-preset", "veryfast",
               "-crf", "23", "-c:a", "aac", "-b:a", "160k", "-t", f"{duration:.3f}",
               "-movflags", "+faststart", "pre.mp4"]
        r = _cmd_with_cancel(str(job.id), cmd, 300, cwd=work)
        if r["code"] != 0 or not pre.exists():
            raise RuntimeError(f"FFmpeg render failed: {r['stderr'][-300:]}")

    out_rel = f"renders/ve_{str(job.id)[:8]}.mp4"
    if srt_path is not None:
        cap = ffmpeg_skill.caption(_rel(pre), out_rel, subtitle_path=_rel(srt_path),
                                   font_size=int(params.get("subtitle_font_size") or 22),
                                   position=str(params.get("subtitle_position") or "bottom"))
        if cap.get("status") not in ("PASS", "PASS_WITH_WARNINGS"):
            raise RuntimeError(f"Subtitle burn failed: {cap.get('error')}")
    else:
        final_abs = root / out_rel
        final_abs.parent.mkdir(parents=True, exist_ok=True)
        r = _run([FFMPEG, "-y", "-i", str(pre), "-c", "copy", "-movflags", "+faststart", str(final_abs)], 120)
        if r["code"] != 0 or not final_abs.exists():
            raise RuntimeError(f"Final copy failed: {r['stderr'][-250:]}")

    set_progress(db, job, 90, "quality")
    thumb = video_quality.make_thumbnail(root / out_rel, root / "renders" / f"ve_{str(job.id)[:8]}_thumb.jpg")
    job.thumbnail_path = thumb
    qa = video_quality.analyze_video(out_rel, require_audio=True, expected_width=w, expected_height=h)
    if srt_path is not None:
        qa["checks"]["subtitle_segments"] = len([1 for line in srt_path.read_text(encoding="utf-8").splitlines() if "-->" in line])
    job.qa_report = qa
    flag_modified(job, "qa_report")
    if qa.get("status") not in ("PASS", "PASS_WITH_WARNINGS"):
        raise RuntimeError(f"Quality check failed: {qa.get('reasons')}")
    job.output_path = out_rel
    job.output_checksum = _sha256_file(root / out_rel)


# ---------------------------------------------------------------------------
# Text-to-video and image-to-video service
# ---------------------------------------------------------------------------
def _scene_prompts(job: VideoJob, params: Dict[str, Any], scene_count: int) -> List[str]:
    explicit = params.get("scene_prompts")
    if isinstance(explicit, list) and explicit:
        return [str(x) for x in explicit][:scene_count]
    base = (job.prompt or "").strip()
    if scene_count <= 1:
        return [base]
    return [f"{base}. Scene {i + 1} of {scene_count}. Keep subject and style consistent." for i in range(scene_count)]


def _generate_scenes(db: Session, job: VideoJob, provider: video_providers.VideoProvider) -> List[Path]:
    params = job.parameters or {}
    w, h = resolve_dimensions(params)
    root = storage_root().resolve()
    work = root / "work" / f"ve_{str(job.id)[:8]}"
    work.mkdir(parents=True, exist_ok=True)
    duration = float(params.get("duration") or 5)
    scene_count = max(1, min(6, int(params.get("scene_count") or 1)))
    # Respect provider limits.
    lim = provider.duration_limits or {}
    max_d = float(lim.get("max", duration) or duration)
    min_d = float(lim.get("min", 1.0) or 1.0)
    per_scene = max(min_d, min(max_d, duration / scene_count))
    if params.get("scene_count") and per_scene * scene_count > float(lim.get("max", 10**9)) * scene_count:
        per_scene = max_d
    mode = job.workflow_type
    image_path = None
    if mode == "image_to_video":
        image_ids = [a["asset_id"] for a in (job.input_assets or []) if isinstance(a, dict) and a.get("role") == "image"]
        asset, err = _validate_image_asset(db, str(job.workspace_id), image_ids[0])
        if err:
            raise RuntimeError(f"Image validation failed: {err}")
        image_path = root / asset.internal_storage_key
    prompts = _scene_prompts(job, params, scene_count)
    plan = []
    outputs = []
    scene_files: List[Path] = []
    for i, sprompt in enumerate(prompts):
        if _cancelled(db, str(job.id)):
            raise video_providers.ProviderCancelled("Cancelled before scene generation")
        set_progress(db, job, 10 + int(55 * i / max(1, len(prompts))), f"generating_scene_{i + 1}")
        out_file = work / f"scene_{i:03d}.mp4"
        scene_params = dict(params)
        scene_params.update({"duration": round(per_scene, 2), "width": w, "height": h,
                             "aspect_ratio": params.get("aspect_ratio") or "9:16",
                             "camera_motion": params.get("camera_motion"),
                             "motion_prompt": params.get("motion_prompt")})
        try:
            result = provider.generate(mode, sprompt, scene_params, out_file, image_path=image_path,
                                       is_cancelled=lambda: _cancelled(db, str(job.id)))
        except video_providers.ProviderBlocked as exc:
            raise video_providers.ProviderBlocked(str(exc))
        except video_providers.ProviderCancelled:
            raise
        except video_providers.ProviderFailed as exc:
            log_job(db, job, f"scene {i + 1} provider error: {str(exc)[:200]}")
            outputs.append({"index": i, "status": "FAILED", "error": str(exc)[:300]})
            job.scene_outputs = outputs
            flag_modified(job, "scene_outputs")
            db.commit()
            raise
        if not out_file.exists() or out_file.stat().st_size < 1000:
            raise RuntimeError(f"Provider reported completion but scene {i + 1} file is missing or empty")
        probe = _run([FFPROBE, "-v", "error", "-show_entries", "stream=codec_type", "-of", "json", str(out_file)], 30)
        if probe["code"] != 0:
            raise RuntimeError(f"Provider scene {i + 1} is not a decodable media file")
        try:
            types = [s.get("codec_type") for s in json.loads(probe["stdout"]).get("streams", [])]
        except Exception:
            types = []
        if "video" not in types:
            raise RuntimeError(f"Provider scene {i + 1} has no video stream")
        scene_files.append(out_file)
        plan.append({"index": i, "prompt": sprompt, "duration": round(per_scene, 2),
                     "provider_job_id": result.get("provider_job_id"), "file": _rel(out_file),
                     "bytes": out_file.stat().st_size})
        outputs.append({"index": i, "status": "COMPLETED", "file": _rel(out_file),
                        "provider_job_id": result.get("provider_job_id"), "bytes": out_file.stat().st_size})
        job.scene_plan = plan
        job.scene_outputs = outputs
        flag_modified(job, "scene_plan")
        flag_modified(job, "scene_outputs")
        db.commit()
    return scene_files


def _assemble_generated(db: Session, job: VideoJob) -> None:
    params = job.parameters or {}
    w, h = resolve_dimensions(params)
    root = storage_root().resolve()
    work = root / "work" / f"ve_{str(job.id)[:8]}"
    nonlocal_placeholder = None  # noqa: F841
    # Scene files are persisted in scene_outputs.
    scenes = [root / o["file"] for o in (job.scene_outputs or []) if o.get("status") == "COMPLETED" and o.get("file")]
    if not scenes:
        raise RuntimeError("No generated scene files to assemble")
    set_progress(db, job, 75, "assembling")
    normalized = []
    for i, sc in enumerate(scenes):
        if _cancelled(db, str(job.id)):
            raise video_providers.ProviderCancelled("Cancelled during assembly")
        norm_rel = f"work/ve_{str(job.id)[:8]}/norm_{i:03d}.mp4"
        res = ffmpeg_skill.fit(_rel(sc), norm_rel, width=w, height=h, method="pad")
        if res.get("status") not in ("PASS", "PASS_WITH_WARNINGS"):
            raise RuntimeError(f"Scene normalization failed: {res.get('error')}")
        normalized.append(norm_rel)
    if len(normalized) == 1:
        joined_rel = normalized[0]
    else:
        joined_rel = f"work/ve_{str(job.id)[:8]}/joined.mp4"
        res = ffmpeg_skill.join(normalized, joined_rel)
        if res.get("status") not in ("PASS", "PASS_WITH_WARNINGS"):
            raise RuntimeError(f"Scene join failed: {res.get('error')}")
    out_rel = f"renders/ve_{str(job.id)[:8]}.mp4"
    preset = "shorts" if h > w else ("square" if w == h else "youtube")
    render = ffmpeg_skill.render(joined_rel, out_rel, preset=preset, width=w, height=h)
    if render.get("status") not in ("PASS", "PASS_WITH_WARNINGS"):
        raise RuntimeError(f"Final render failed: {render.get('error')}")
    set_progress(db, job, 90, "quality")
    thumb = video_quality.make_thumbnail(root / out_rel, root / "renders" / f"ve_{str(job.id)[:8]}_thumb.jpg")
    job.thumbnail_path = thumb
    qa = video_quality.analyze_video(out_rel, require_audio=True, expected_width=w, expected_height=h)
    if job.workflow_type == "image_to_video":
        # Motion check: compare first and last decoded frames.
        first = work / "motion_first.png"
        last = work / "motion_last.png"
        dur = float((qa.get("probe") or {}).get("duration") or 1.0)
        _run([FFMPEG, "-y", "-ss", "0.05", "-i", str(root / out_rel), "-frames:v", "1", str(first)], 30)
        _run([FFMPEG, "-y", "-ss", str(max(0.1, dur - 0.15)), "-i", str(root / out_rel), "-frames:v", "1", str(last)], 30)
        motion = None
        if first.exists() and last.exists():
            motion = _sha256_file(first) != _sha256_file(last)
        qa["checks"]["motion_detected"] = motion
        if motion is False:
            qa["checks"].setdefault("warnings", []).append("first and last frames are identical; no visible motion detected")
            if qa.get("status") == "PASS":
                qa["status"] = "PASS_WITH_WARNINGS"
    job.qa_report = qa
    flag_modified(job, "qa_report")
    if qa.get("status") not in ("PASS", "PASS_WITH_WARNINGS"):
        raise RuntimeError(f"Quality check failed: {qa.get('reasons')}")
    job.output_path = out_rel
    job.output_checksum = _sha256_file(root / out_rel)


# ---------------------------------------------------------------------------
# Job lifecycle
# ---------------------------------------------------------------------------
def job_to_dict(job: VideoJob) -> Dict[str, Any]:
    return {
        "id": str(job.id), "workspace_id": str(job.workspace_id), "user_id": job.user_id,
        "project_id": job.project_id, "workflow_type": job.workflow_type, "provider": job.provider,
        "prompt": job.prompt, "input_assets": job.input_assets or [], "parameters": job.parameters or {},
        "status": job.status, "progress": job.progress, "stage": job.stage,
        "error": job.error, "error_code": job.error_code, "blocked": job.error_code in ("PROVIDER_NOT_CONFIGURED", "PROVIDER_BLOCKED"),
        "scene_plan": job.scene_plan or [], "scene_outputs": job.scene_outputs or [],
        "output_path": job.output_path, "thumbnail_path": job.thumbnail_path,
        "output_checksum": job.output_checksum, "qa_report": job.qa_report or {},
        "approval_id": str(job.approval_id) if job.approval_id else None,
        "approval_status": job.approval_status, "publish_approval_id": str(job.publish_approval_id) if job.publish_approval_id else None,
        "publish_approved": bool(job.publish_approved),
        "cost_estimate": job.cost_estimate, "cost_actual": job.cost_actual, "currency": job.currency,
        "cost_approved": bool(job.cost_approved), "cancel_requested": bool(job.cancel_requested),
        "attempt": job.attempt, "logs": job.logs or [],
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


def create_job(db: Session, workspace_id: str, user_id: str, data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]], int]:
    """Returns (job_dict, error_dict, http_status)."""
    workflow = str(data.get("workflow_type") or "faceless")
    if workflow not in ("faceless", "text_to_video", "image_to_video"):
        return None, {"error": "workflow_type must be faceless, text_to_video or image_to_video"}, 400
    provider_name = str(data.get("provider") or ("local_faceless" if workflow == "faceless" else "comfyui"))
    provider = video_providers.get_provider(provider_name)
    if not provider:
        return None, {"error": f"Unknown provider {provider_name}", "providers": list(video_providers.PROVIDERS)}, 400
    if workflow not in provider.modes:
        return None, {"error": f"Provider {provider_name} does not support {workflow}. Supported: {provider.modes}"}, 400

    params = dict(data.get("parameters") or {})
    prompt = (data.get("prompt") or "").strip()
    if workflow in ("text_to_video", "image_to_video") and not prompt:
        return None, {"error": "prompt is required"}, 400
    if workflow == "faceless" and not prompt and not params.get("script"):
        return None, {"error": "prompt or parameters.script is required"}, 400

    duration = float(params.get("duration") or (12 if workflow == "faceless" else 5))
    if duration <= 0 or duration > 600:
        return None, {"error": "duration must be between 1 and 600 seconds"}, 400
    if workflow == "faceless" and provider.type == "local" and "duration" not in params and not params.get("script"):
        params["duration"] = duration
    lim = provider.duration_limits or {}
    if workflow != "faceless" and provider.configured(workflow):
        per_scene_max = float(lim.get("max", 10))
        scene_count = max(1, int(params.get("scene_count") or 1))
        if duration / scene_count > per_scene_max + 0.01:
            return None, {"error": f"Provider {provider_name} allows at most {per_scene_max}s per scene. "
                                   f"Use scene_count >= {int((duration + per_scene_max - 0.01) // per_scene_max)} or a shorter duration."}, 400

    # Validate input assets.
    inputs: List[Dict[str, str]] = []
    raw_assets = data.get("input_assets") or []
    if workflow == "image_to_video":
        image_ids = [a.get("asset_id") for a in raw_assets if isinstance(a, dict) and a.get("role") == "image"]
        if not image_ids:
            image_ids = [data.get("image_asset_id")] if data.get("image_asset_id") else []
        if not image_ids:
            return None, {"error": "Image-to-video needs an uploaded image asset id"}, 400
        asset, err = _validate_image_asset(db, workspace_id, str(image_ids[0]))
        if err:
            return None, {"error": err}, 400
        params.setdefault("aspect_ratio", "16:9")
        inputs.append({"role": "image", "asset_id": str(asset.id)})
    for a in raw_assets:
        if not isinstance(a, dict):
            continue
        role = a.get("role")
        aid = a.get("asset_id")
        if not role or not aid or role == "image" and workflow == "image_to_video" and any(x["asset_id"] == str(aid) for x in inputs):
            continue
        if role in ("voiceover", "music"):
            asset, err = _validate_audio_asset(db, workspace_id, str(aid))
            if err:
                return None, {"error": f"{role}: {err}"}, 400
            inputs.append({"role": role, "asset_id": str(asset.id)})
        elif role == "image":
            asset, err = _validate_image_asset(db, workspace_id, str(aid))
            if err:
                return None, {"error": f"image: {err}"}, 400
            inputs.append({"role": "image", "asset_id": str(asset.id)})
    for sid in params.get("scene_images") or []:
        asset, err = _validate_image_asset(db, workspace_id, str(sid))
        if err:
            return None, {"error": f"scene_images: {err}"}, 400

    # Cost and approval gate. Cloud providers are never called without explicit approval.
    est = estimate(provider_name, workflow, duration)
    cost_known = est.get("known", False)
    estimated_cost = est.get("estimated_cost")
    approved_cost = bool(data.get("approved_cost"))
    if provider.type == "cloud":
        if est.get("approval_required"):
            if not cost_known or estimated_cost is None:
                return None, {"error": "PRICE_NOT_CONFIGURED",
                              "message": f"Price for cloud provider {provider_name} is unknown. Configure its price env var; paid generation is blocked until then.",
                              "estimate": est}, 402
            if not est.get("within_spending_limit"):
                return None, {"error": "SPENDING_LIMIT_EXCEEDED",
                              "message": f"Estimated cost {estimated_cost} {est.get('currency')} is above the configured spending limit.",
                              "estimate": est}, 402
            if not approved_cost:
                return None, {"error": "COST_APPROVAL_REQUIRED",
                              "message": "Paid generation needs explicit approval. Review the estimate and resubmit with approved_cost=true.",
                              "estimate": est}, 402

    job = VideoJob(
        id=new_uuid(), workspace_id=workspace_id, user_id=str(user_id), project_id=data.get("project_id"),
        workflow_type=workflow, provider=provider_name, prompt=prompt, input_assets=inputs,
        parameters=params, status="QUEUED", progress=0, stage="queued",
        scene_plan=[], scene_outputs=[], qa_report={},
        cost_estimate=estimated_cost if cost_known else None, currency="USD",
        cost_approved=approved_cost, logs=[{"at": _now().isoformat(), "message": "job queued"}],
        created_at=_now(), updated_at=_now(),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job_to_dict(job), None, 201


def execute_job(job_id: str, db: Optional[Session] = None) -> Dict[str, Any]:
    """Run a queued job synchronously. Safe against duplicate execution."""
    from app.database import SessionLocal
    own = db is None
    db = db or SessionLocal()
    job = None
    try:
        job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
        if not job:
            return {"error": "job not found"}
        if job.status == "RUNNING":
            return {"error": "job is already running"}
        if job.status == "SUCCEEDED":
            return {"error": "job already succeeded"}
        if job.status == "CANCELLED" and job.cancel_requested:
            return {"error": "job is cancelled"}
        with _ACTIVE_LOCK:
            if job_id in _ACTIVE_JOBS:
                return {"error": "job already active"}
            max_conc = max(1, int(os.getenv("VIDEO_MAX_CONCURRENT_JOBS", "1") or 1))
            if len(_ACTIVE_JOBS) >= max_conc:
                log_job(db, job, "concurrency limit reached; stays queued")
                return {"error": "CONCURRENCY_LIMIT", "job": job_to_dict(job)}
            _ACTIVE_JOBS[job_id] = "running"
        job.status = "RUNNING"
        job.started_at = _now()
        job.completed_at = None
        job.error = None
        job.error_code = None
        job.progress = 0
        job.stage = "starting"
        job.attempt = int(job.attempt or 1)
        job.cancel_requested = False
        db.commit()
        log_job(db, job, f"started attempt={job.attempt} provider={job.provider} workflow={job.workflow_type}")

        provider = video_providers.get_provider(job.provider)
        try:
            if provider is None:
                raise video_providers.ProviderBlocked(f"Provider {job.provider} is not registered")
            if not provider.configured(job.workflow_type):
                reason = provider.failure_reason(job.workflow_type) or "provider is not configured"
                if job.workflow_type == "faceless":
                    raise video_providers.ProviderBlocked(reason)
                raise video_providers.ProviderBlocked(
                    f"{job.workflow_type.replace('_', '-')} is BLOCKED: {reason} "
                    "The free local faceless workflow is available without a paid API.")
            if job.workflow_type == "faceless":
                _render_faceless(db, job, provider)
            else:
                _generate_scenes(db, job, provider)
                _assemble_generated(db, job)
            job.status = "SUCCEEDED"
            job.stage = "completed"
            job.progress = 100
            job.completed_at = _now()
            if job.provider in ("replicate", "fal"):
                job.cost_actual = job.cost_estimate
            # Boss approval record for the final video.
            approval = Approval(
                id=new_uuid(), workspace_id=job.workspace_id, project_id=None,
                approval_type="VIDEO_FINAL", status="PENDING", requested_by="video-orchestrator",
                payload={"video_job_id": str(job.id), "output_path": job.output_path,
                         "qa_status": (job.qa_report or {}).get("status"), "workflow_type": job.workflow_type},
            )
            db.add(approval)
            db.commit()
            db.refresh(approval)
            job.approval_id = str(approval.id)
            job.approval_status = "PENDING"
            db.commit()
            log_job(db, job, f"succeeded output={job.output_path}")
        except video_providers.ProviderCancelled as exc:
            job.status = "CANCELLED"
            job.stage = "cancelled"
            job.error = str(exc)[:300]
            job.error_code = "CANCELLED"
            job.completed_at = _now()
            db.commit()
            log_job(db, job, "cancelled")
        except video_providers.ProviderBlocked as exc:
            job.status = "FAILED"
            job.stage = "blocked"
            job.error = str(exc)[:600]
            job.error_code = "PROVIDER_NOT_CONFIGURED"
            job.completed_at = _now()
            db.commit()
            log_job(db, job, f"blocked: {str(exc)[:200]}")
        except video_providers.ProviderFailed as exc:
            job.status = "FAILED"
            job.stage = "provider_failed"
            job.error = str(exc)[:600]
            job.error_code = "PROVIDER_ERROR"
            job.completed_at = _now()
            db.commit()
            log_job(db, job, f"provider failed: {str(exc)[:200]}")
        except Exception as exc:
            job.status = "FAILED"
            job.stage = "failed"
            job.error = str(exc)[:600]
            job.error_code = "RENDER_ERROR"
            job.completed_at = _now()
            db.commit()
            log_job(db, job, f"failed: {str(exc)[:200]}")
        db.refresh(job)
        return job_to_dict(job)
    finally:
        _ACTIVE_JOBS.pop(job_id, None)
        if own:
            db.close()


def enqueue_job(job_id: str) -> None:
    """Start a queued job in a background thread."""
    def _worker():
        from app.database import SessionLocal
        s = SessionLocal()
        try:
            execute_job(job_id, s)
        except Exception:
            pass
        finally:
            s.close()
    threading.Thread(target=_worker, daemon=True, name=f"video-job-{job_id[:8]}").start()


def cancel_job(db: Session, workspace_id: str, job_id: str) -> Optional[Dict[str, Any]]:
    job = db.query(VideoJob).filter(VideoJob.id == job_id, VideoJob.workspace_id == workspace_id).first()
    if not job:
        return None
    if job.status in ("SUCCEEDED", "FAILED", "CANCELLED"):
        return {"cancelled": False, "status": job.status, "detail": "job is not active"}
    job.cancel_requested = True
    if job.status == "QUEUED":
        job.status = "CANCELLED"
        job.stage = "cancelled"
        job.error = "Cancelled by user while queued"
        job.error_code = "CANCELLED"
        job.completed_at = _now()
        db.commit()
        return {"cancelled": True, "status": "CANCELLED"}
    proc = _PROCS.get(job_id)
    if proc is not None:
        try:
            proc.kill()
        except Exception:
            pass
    job.updated_at = _now()
    db.commit()
    return {"cancelled": True, "status": job.status, "detail": "cancel requested for running job"}


def retry_job(db: Session, workspace_id: str, job_id: str, run_now: bool = True) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    job = db.query(VideoJob).filter(VideoJob.id == job_id, VideoJob.workspace_id == workspace_id).first()
    if not job:
        return None, "job not found"
    if job.status == "RUNNING":
        return None, "job is running"
    if job.status == "QUEUED":
        return None, "job is already queued"
    job.status = "QUEUED"
    job.progress = 0
    job.stage = "queued"
    job.error = None
    job.error_code = None
    job.cancel_requested = False
    job.attempt = int(job.attempt or 1) + 1
    job.started_at = None
    job.completed_at = None
    log_job(db, job, f"requeued attempt={job.attempt}")
    db.commit()
    if run_now:
        return execute_job(str(job.id), db), None
    db.refresh(job)
    return job_to_dict(job), None


def process_queue(db: Session, workspace_id: str) -> Dict[str, Any]:
    """Run queued jobs for the workspace up to the configured concurrency limit."""
    max_conc = max(1, int(os.getenv("VIDEO_MAX_CONCURRENT_JOBS", "1") or 1))
    queued = db.query(VideoJob).filter(VideoJob.workspace_id == workspace_id,
                                       VideoJob.status == "QUEUED").order_by(VideoJob.created_at.asc()).all()
    started = []
    for job in queued:
        if len(_ACTIVE_JOBS) >= max_conc:
            break
        # Run in a thread so the API returns quickly; caller can poll jobs.
        enqueue_job(str(job.id))
        started.append(str(job.id))
    return {"queued": len(queued), "started": started, "max_concurrent": max_conc}


def edit_job(db: Session, workspace_id: str, job_id: str, changes: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Edit faceless job inputs (scene order, images, voiceover, music, subtitles, transition) and re-render."""
    job = db.query(VideoJob).filter(VideoJob.id == job_id, VideoJob.workspace_id == workspace_id).first()
    if not job:
        return None, "job not found"
    if job.workflow_type != "faceless":
        return None, "Editing is implemented for faceless jobs; for generated jobs create a new revision with changed parameters."
    if job.status == "RUNNING":
        return None, "cannot edit a running job"
    params = dict(job.parameters or {})
    for key in ("scene_order", "scene_texts", "subtitle_chars", "subtitle_font_size", "subtitle_position",
                "transition", "music_volume", "subtitles"):
        if key in changes:
            params[key] = changes[key]
    if "scene_images" in changes and isinstance(changes["scene_images"], list):
        for sid in changes["scene_images"]:
            _, err = _validate_image_asset(db, workspace_id, str(sid))
            if err:
                return None, f"scene_images: {err}"
        params["scene_images"] = [str(s) for s in changes["scene_images"]]
    if "script" in changes:
        params["script"] = str(changes["script"])
    if "prompt" in changes:
        job.prompt = str(changes["prompt"])
    if "provider" in changes:
        if changes["provider"] != "local_faceless":
            return None, "Faceless jobs use the local_faceless provider"
    assets = [a for a in (job.input_assets or []) if a.get("role") == "image"] if params.get("scene_images") is not None else list(job.input_assets or [])
    if "voiceover_asset_id" in changes:
        assets = [a for a in assets if a.get("role") != "voiceover"]
        if changes["voiceover_asset_id"]:
            _, err = _validate_audio_asset(db, workspace_id, str(changes["voiceover_asset_id"]))
            if err:
                return None, f"voiceover: {err}"
            assets.append({"role": "voiceover", "asset_id": str(changes["voiceover_asset_id"])})
    if "music_asset_id" in changes:
        assets = [a for a in assets if a.get("role") != "music"]
        if changes["music_asset_id"]:
            _, err = _validate_audio_asset(db, workspace_id, str(changes["music_asset_id"]))
            if err:
                return None, f"music: {err}"
            assets.append({"role": "music", "asset_id": str(changes["music_asset_id"])})
    job.input_assets = assets
    job.parameters = params
    flag_modified(job, "input_assets")
    flag_modified(job, "parameters")
    job.status = "QUEUED"
    job.progress = 0
    job.stage = "queued_for_edit"
    job.error = None
    job.error_code = None
    job.cancel_requested = False
    job.attempt = int(job.attempt or 1) + 1
    log_job(db, job, "edited; queued for re-render")
    db.commit()
    return job_to_dict(job), None


def decide_approval(db: Session, workspace_id: str, job_id: str, action: str, kind: str = "final",
                    note: Optional[str] = None, actor: str = "boss") -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    job = db.query(VideoJob).filter(VideoJob.id == job_id, VideoJob.workspace_id == workspace_id).first()
    if not job:
        return None, "job not found"
    if job.status != "SUCCEEDED":
        return None, "Only a succeeded job can be approved"
    action = action.lower()
    if action not in ("approve", "reject", "request_revision"):
        return None, "action must be approve, reject or request_revision"
    if kind == "publish":
        if action == "approve" and job.approval_status != "APPROVED":
            return None, "Approve the final video before approving publishing"
        approval = Approval(
            id=new_uuid(), workspace_id=workspace_id, project_id=None,
            approval_type="VIDEO_PUBLISHING", status="APPROVED" if action == "approve" else "REJECTED",
            requested_by="video-orchestrator",
            payload={"video_job_id": str(job.id), "output_path": job.output_path, "note": note or ""},
        )
        db.add(approval)
        db.commit()
        db.refresh(approval)
        job.publish_approval_id = str(approval.id)
        job.publish_approved = action == "approve"
        db.commit()
        log_job(db, job, f"publish approval {approval.status}")
        return job_to_dict(job), None
    if job.approval_id:
        approval = db.query(Approval).filter(Approval.id == job.approval_id).first()
        if not approval:
            approval = Approval(id=job.approval_id, workspace_id=workspace_id, approval_type="VIDEO_FINAL",
                                status="PENDING", requested_by="video-orchestrator", payload={})
            db.add(approval)
    else:
        approval = Approval(id=new_uuid(), workspace_id=workspace_id, approval_type="VIDEO_FINAL",
                            status="PENDING", requested_by="video-orchestrator", payload={"video_job_id": str(job.id)})
        db.add(approval)
        job.approval_id = str(approval.id)
    approval.status = {"approve": "APPROVED", "reject": "REJECTED", "request_revision": "REVISION_REQUESTED"}[action]
    approval.decided_by = actor
    approval.decided_at = _now().isoformat()
    approval.reason = note or ""
    job.approval_status = approval.status
    if action != "approve":
        job.publish_approved = False
    db.commit()
    log_job(db, job, f"final approval {approval.status}")
    return job_to_dict(job), None


def recover_interrupted_video_jobs(db: Session) -> Dict[str, Any]:
    jobs = db.query(VideoJob).filter(VideoJob.status == "RUNNING").all()
    for job in jobs:
        job.status = "FAILED"
        job.stage = "interrupted"
        job.error_code = "INTERRUPTED"
        job.error = "Backend restarted while this job was running. Use retry to run it again."
        job.completed_at = _now()
        logs = list(job.logs or [])
        logs.append({"at": _now().isoformat(), "message": "recovered after backend restart: marked FAILED (retryable)"})
        job.logs = logs[-200:]
        flag_modified(job, "logs")
    queued = db.query(VideoJob).filter(VideoJob.status == "QUEUED").count()
    if jobs:
        db.commit()
    return {"interrupted_jobs": len(jobs), "queued_jobs": queued}
