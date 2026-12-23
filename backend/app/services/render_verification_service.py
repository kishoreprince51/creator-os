"""Render Verification Service for Creator OS.

Verifies rendered output files: probe, black-frame detection, frozen-frame
detection, audio presence, corruption check, and A/V sync.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from app.services.ffmpeg_skill_adapter import _validate_path, _run_ffmpeg, _probe_file
from app.services.media_probe_service import media_probe_service


class RenderVerificationService:
    """Verifies rendered output files for quality and integrity."""

    def verify(self, output_path: str) -> Dict[str, Any]:
        """Full verification of a rendered output file."""
        checks = {}
        overall = "PASS"

        # 1. File existence and probe
        try:
            p = _validate_path(output_path)
        except Exception as e:
            return {"status": "FAILED", "error": str(e), "checks": {}}

        probe = _probe_file(p)
        if probe["status"] != "OK":
            return {"status": "FAILED", "error": f"Cannot probe: {probe.get('error')}", "checks": {"probe": "FAIL"}}
        checks["probe"] = "PASS"
        checks["duration"] = probe.get("duration")
        checks["resolution"] = f"{probe.get('width')}x{probe.get('height')}"
        checks["video_streams"] = probe.get("video_streams", 0)
        checks["audio_streams"] = probe.get("audio_streams", 0)

        # 2. Corruption check
        corr = _run_ffmpeg(["ffmpeg", "-v", "error", "-i", str(p), "-f", "null", "-"], timeout=300)
        if corr.get("stderr", "").strip():
            checks["corruption"] = "FAIL"
            checks["corruption_details"] = corr["stderr"][-300:]
            overall = "FAIL"
        else:
            checks["corruption"] = "PASS"

        # 3. Black frame detection
        black = media_probe_service.detect_black_frames(str(p.relative_to(p.parents[len(p.parts) - len(_validate_path(output_path).relative_to(storage_root()).parts) - 1])) if False else output_path)
        # Simplify: just call with the path
        black = media_probe_service.detect_black_frames(output_path)
        checks["black_frames"] = black.get("black_frame_count", 0)
        if black.get("has_black_frames"):
            checks["black_frame_check"] = "FAIL"
            overall = "PASS_WITH_WARNINGS"
        else:
            checks["black_frame_check"] = "PASS"

        # 4. Frozen frame detection
        frozen = media_probe_service.detect_frozen_frames(output_path)
        checks["frozen_frames"] = frozen.get("frozen_frame_count", 0)
        if frozen.get("has_frozen_frames"):
            checks["frozen_frame_check"] = "FAIL"
            overall = "PASS_WITH_WARNINGS"
        else:
            checks["frozen_frame_check"] = "PASS"

        # 5. Audio presence
        audio_sync = media_probe_service.check_audio_sync(output_path)
        checks["audio_present"] = audio_sync.get("has_audio", False)
        checks["av_synced"] = audio_sync.get("synced", False)
        if not audio_sync.get("has_audio"):
            checks["audio_check"] = "FAIL"
            overall = "PASS_WITH_WARNINGS"
        else:
            checks["audio_check"] = "PASS"

        # 6. Minimum duration check
        duration = probe.get("duration", 0) or 0
        if duration < 1.0:
            checks["duration_check"] = "FAIL"
            overall = "FAIL"
        else:
            checks["duration_check"] = "PASS"

        # 7. Resolution check
        w = probe.get("width", 0) or 0
        h = probe.get("height", 0) or 0
        if w < 320 or h < 240:
            checks["resolution_check"] = "FAIL"
            overall = "FAIL"
        else:
            checks["resolution_check"] = "PASS"

        return {
            "status": overall,
            "output_path": output_path,
            "checks": checks,
            "verified_at": __import__("datetime").datetime.utcnow().isoformat(),
        }

    def verify_batch(self, output_paths: List[str]) -> List[Dict[str, Any]]:
        """Verify multiple output files."""
        return [self.verify(p) for p in output_paths]


render_verification_service = RenderVerificationService()
from app.services.media_storage import storage_root
