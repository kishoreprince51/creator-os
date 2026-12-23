"""Media quality reporting.

Basic checks use FFprobe and FFmpeg. Advanced adapters are optional and fail
closed when their dependencies are not installed.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.services import ffmpeg_service as ff


def _probe(path: str) -> Dict[str, Any]:
    return ff.probe(path)


def basic_quality_report(path: str) -> Dict[str, Any]:
    info = _probe(path)
    fmt = info.get("format", {})
    streams = info.get("streams", [])
    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
    vs = video_streams[0] if video_streams else {}
    issues: List[str] = []
    if not video_streams:
        issues.append("missing video stream")
    if not audio_streams:
        issues.append("missing audio stream")
    duration = float(fmt.get("duration") or 0)
    if duration <= 0:
        issues.append("invalid duration")
    width = int(vs.get("width") or 0)
    height = int(vs.get("height") or 0)
    if width < 320 or height < 240:
        issues.append("low resolution")
    return {
        "path": path,
        "duration": duration,
        "width": width,
        "height": height,
        "video_streams": len(video_streams),
        "audio_streams": len(audio_streams),
        "issues": issues,
        "passed": not issues,
    }


def black_frame_check(path: str) -> Dict[str, Any]:
    if not ff.FFMPEG:
        return {"available": False, "error": "ffmpeg not found"}
    cmd = [ff.FFMPEG, "-i", path, "-vf", "blackdetect=d=0.5:pix_th=0.10", "-an", "-f", "null", "-"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=ff.TIMEOUT)
        output = (r.stderr or "") + (r.stdout or "")
        detected = "black_start" in output or "blackdetect" in output
        return {"available": True, "black_frames_detected": detected, "raw": output[-1000:]}
    except Exception as exc:
        return {"available": False, "error": str(exc)}


def scene_boundaries(path: str) -> Dict[str, Any]:
    try:
        import scenedetect  # type: ignore
    except Exception:
        return {"available": False, "error": "PySceneDetect is not installed", "scenes": []}
    # Optional integration point. The dependency is not required.
    return {"available": True, "scenes": [], "note": "PySceneDetect installed; detector wiring is optional"}


def word_alignment(path: str, language: Optional[str] = None) -> Dict[str, Any]:
    try:
        import whisperx  # type: ignore
    except Exception:
        return {"available": False, "error": "whisperX is not installed", "segments": []}
    return {"available": True, "segments": [], "note": "whisperX installed; alignment wiring is optional"}


def quality_report(path: str) -> Dict[str, Any]:
    report = basic_quality_report(path)
    report["black_frames"] = black_frame_check(path)
    report["scene_detection"] = scene_boundaries(path)
    report["word_alignment"] = word_alignment(path)
    return report
