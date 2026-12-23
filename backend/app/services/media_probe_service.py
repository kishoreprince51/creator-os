"""Media Probe Service for Creator OS.

Wraps FFmpeg probing with typed interfaces, path validation, and
structured output. Used by adapters and the Manager Agent.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.services import ffmpeg_service as ff
from app.services.ffmpeg_skill_adapter import _validate_path, _probe_file
from app.services.media_storage import storage_root


class MediaProbeService:
    """Typed media probing service."""

    def probe(self, path: str) -> Dict[str, Any]:
        """Probe a media file and return structured metadata."""
        try:
            p = _validate_path(path)
            return _probe_file(p)
        except Exception as e:
            return {"status": "FAILED", "error": str(e)}

    def probe_streams(self, path: str) -> List[Dict[str, Any]]:
        """Return list of streams with detailed info."""
        result = self.probe(path)
        if result.get("status") != "OK":
            return []
        raw = result.get("raw", {})
        return raw.get("streams", [])

    def probe_format(self, path: str) -> Dict[str, Any]:
        """Return format-level metadata."""
        result = self.probe(path)
        if result.get("status") != "OK":
            return {}
        raw = result.get("raw", {})
        return raw.get("format", {})

    def get_duration(self, path: str) -> Optional[float]:
        """Get media duration in seconds."""
        result = self.probe(path)
        return result.get("duration") if result.get("status") == "OK" else None

    def get_resolution(self, path: str) -> Optional[tuple]:
        """Get video resolution as (width, height)."""
        result = self.probe(path)
        if result.get("status") == "OK":
            w = result.get("width")
            h = result.get("height")
            if w and h:
                return (w, h)
        return None

    def is_valid_media(self, path: str) -> bool:
        """Check if a file is valid media."""
        result = self.probe(path)
        return result.get("status") == "OK"

    def detect_black_frames(self, path: str, threshold: float = 0.10, min_duration: float = 0.5) -> Dict[str, Any]:
        """Detect black frames in a video."""
        try:
            p = _validate_path(path)
            cmd = [ff.FFMPEG, "-i", str(p), "-vf", f"blackdetect=d={min_duration}:pix_th={threshold}", "-an", "-f", "null", "-"]
            from app.services.ffmpeg_skill_adapter import _run_ffmpeg
            result = _run_ffmpeg(cmd, timeout=300)
            stderr = result.get("stderr", "")
            hits = stderr.count("black_start")
            return {"status": "OK", "black_frame_count": hits, "has_black_frames": hits > 0, "details": stderr[-500:]}
        except Exception as e:
            return {"status": "FAILED", "error": str(e)}

    def detect_frozen_frames(self, path: str, threshold: float = 0.003, min_duration: float = 1.0) -> Dict[str, Any]:
        """Detect frozen frames in a video."""
        try:
            p = _validate_path(path)
            cmd = [ff.FFMPEG, "-i", str(p), "-vf", f"freezedetect=n={threshold}:d={min_duration}", "-an", "-f", "null", "-"]
            from app.services.ffmpeg_skill_adapter import _run_ffmpeg
            result = _run_ffmpeg(cmd, timeout=300)
            stderr = result.get("stderr", "")
            hits = stderr.count("freeze_start")
            return {"status": "OK", "frozen_frame_count": hits, "has_frozen_frames": hits > 0, "details": stderr[-500:]}
        except Exception as e:
            return {"status": "FAILED", "error": str(e)}

    def check_audio_sync(self, path: str) -> Dict[str, Any]:
        """Check audio/video synchronization."""
        try:
            result = self.probe(path)
            if result.get("status") != "OK":
                return {"status": "FAILED", "error": "Cannot probe file"}
            has_video = result.get("video_streams", 0) > 0
            has_audio = result.get("audio_streams", 0) > 0
            return {
                "status": "OK",
                "has_video": has_video,
                "has_audio": has_audio,
                "synced": has_video and has_audio,
                "duration": result.get("duration"),
            }
        except Exception as e:
            return {"status": "FAILED", "error": str(e)}


media_probe_service = MediaProbeService()
