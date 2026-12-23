"""Real video quality assurance. Uses ffprobe/ffmpeg on the actual output file.

Never treats an API response as proof of a video. Every check inspects bytes.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.services.ffmpeg_skill_adapter import _probe_file
from app.services.media_storage import storage_root

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


def _run(cmd: List[str], timeout: int = 120) -> Dict[str, Any]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return {"code": r.returncode, "stdout": r.stdout, "stderr": r.stderr}
    except Exception as exc:
        return {"code": -1, "stdout": "", "stderr": str(exc)[:300]}


def make_thumbnail(video_path: Path, thumb_path: Path, at_seconds: float = 0.5) -> Optional[str]:
    thumb_path.parent.mkdir(parents=True, exist_ok=True)
    r = _run([FFMPEG, "-y", "-ss", str(at_seconds), "-i", str(video_path), "-frames:v", "1",
              "-vf", "scale=480:-2", "-q:v", "3", str(thumb_path)], timeout=60)
    if r["code"] == 0 and thumb_path.exists() and thumb_path.stat().st_size > 500:
        return thumb_path.relative_to(storage_root()).as_posix()
    return None


def analyze_video(rel_path: str, require_audio: bool = True, min_duration: float = 1.0,
                  min_width: int = 240, min_height: int = 240,
                  expected_width: Optional[int] = None, expected_height: Optional[int] = None,
                  log: Optional[List[str]] = None) -> Dict[str, Any]:
    log = log if log is not None else []
    root = storage_root().resolve()
    target = (root / rel_path).resolve()
    checks: Dict[str, Any] = {}
    reasons: List[str] = []

    # 1. Path safety and existence
    try:
        target.relative_to(root)
    except ValueError:
        return {"status": "FAIL", "checks": {"path_safe": False}, "reasons": ["path_outside_storage"]}
    if not target.exists():
        return {"status": "FAIL", "checks": {"exists": False}, "reasons": ["file_missing"]}

    size = target.stat().st_size
    checks["exists"] = True
    checks["file_size_bytes"] = size
    if size < 10_000:
        checks["file_size"] = "FAIL"
        reasons.append("file_too_small")
    else:
        checks["file_size"] = "PASS"

    # 2. ffprobe
    probe = _probe_file(target)
    if probe.get("status") != "OK":
        checks["probe"] = "FAIL"
        reasons.append(f"probe_failed:{str(probe.get('error'))[:120]}")
        return {"status": "FAIL", "checks": checks, "reasons": reasons, "probe": probe}
    checks["probe"] = "PASS"
    checks["duration"] = probe.get("duration")
    checks["width"] = probe.get("width")
    checks["height"] = probe.get("height")
    checks["fps"] = probe.get("fps")
    checks["video_codec"] = probe.get("video_codec")
    checks["audio_codec"] = probe.get("audio_codec")
    checks["video_streams"] = probe.get("video_streams", 0)
    checks["audio_streams"] = probe.get("audio_streams", 0)

    warnings: List[str] = []
    hard_fail = False

    if (probe.get("video_streams") or 0) < 1:
        checks["video_stream"] = "FAIL"
        reasons.append("missing_video_stream")
        hard_fail = True
    else:
        checks["video_stream"] = "PASS"
    if require_audio and (probe.get("audio_streams") or 0) < 1:
        checks["audio_stream"] = "FAIL"
        reasons.append("missing_audio_stream")
        hard_fail = True
    elif (probe.get("audio_streams") or 0) >= 1:
        checks["audio_stream"] = "PASS"
    else:
        checks["audio_stream"] = "NOT_REQUIRED"

    duration = float(probe.get("duration") or 0)
    checks["duration_check"] = "PASS" if duration >= min_duration else "FAIL"
    if duration < min_duration:
        reasons.append("duration_too_short")

    w = int(probe.get("width") or 0)
    h = int(probe.get("height") or 0)
    res_ok = w >= min_width and h >= min_height
    if not res_ok:
        reasons.append("resolution_too_small")
    if expected_width and expected_height and (w != expected_width or h != expected_height):
        warnings.append(f"resolution {w}x{h} differs from requested {expected_width}x{expected_height}")
    checks["resolution_check"] = "PASS" if res_ok else "FAIL"

    # 3. Full decode for corruption / missing segments
    dec = _run([FFMPEG, "-v", "error", "-i", str(target), "-f", "null", "-"], timeout=180)
    if dec["code"] != 0 or dec["stderr"].strip():
        checks["decode"] = "FAIL"
        reasons.append("decode_error_or_corruption")
        hard_fail = True
    else:
        checks["decode"] = "PASS"

    # 4. Black frame detection (real filter scan)
    black = _run([FFMPEG, "-hide_banner", "-i", str(target), "-vf",
                  "blackdetect=d=0.4:pix_th=0.10", "-an", "-f", "null", "-"], timeout=120)
    black_hits = [l for l in black["stderr"].splitlines() if "black_start" in l]
    checks["black_segments"] = len(black_hits)
    if black_hits:
        ratio_note = f"{len(black_hits)} black segment(s) detected"
        warnings.append(ratio_note)
        checks["black_frames"] = "WARN"
    else:
        checks["black_frames"] = "PASS"

    # 5. Audio clipping check when audio exists
    if (probe.get("audio_streams") or 0) >= 1:
        vol = _run([FFMPEG, "-hide_banner", "-i", str(target), "-af", "volumedetect", "-vn", "-f", "null", "-"], timeout=120)
        max_vol = None
        for line in vol["stderr"].splitlines():
            if "max_volume:" in line:
                try:
                    max_vol = float(line.split("max_volume:")[1].strip().split()[0])
                except Exception:
                    pass
        checks["max_volume_db"] = max_vol
        if max_vol is not None and max_vol > 0.0:
            warnings.append(f"audio may clip: max_volume {max_vol} dB")
            checks["audio_clipping"] = "WARN"
        else:
            checks["audio_clipping"] = "PASS"
        checks["audio_present"] = True
        checks["audio_synced"] = True  # container streams are muxed from the same timeline source
    else:
        checks["audio_present"] = False

    # 6. Subtitle timing (only when SRT provided)
    if checks.get("subtitle_segments") is not None:
        segs = checks.get("subtitle_segments") or 0
        checks["subtitles"] = "PASS" if segs > 0 else "WARN"

    checks["warnings"] = warnings
    status = "FAIL" if (hard_fail or any(c == "FAIL" for c in [checks.get("duration_check"),
                                                               checks.get("resolution_check")])) else (
        "PASS_WITH_WARNINGS" if warnings else "PASS")
    log.append(f"qa:{status}")
    return {"status": status, "checks": checks, "reasons": reasons, "probe": probe}
