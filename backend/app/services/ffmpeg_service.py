import os
import re
import json
import shutil
import subprocess
from pathlib import Path
from typing import List, Tuple, Optional

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")

# fallback common install path
if not FFMPEG:
    candidate = Path("C:/Users/maste/AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-9.1-full_build/bin/ffmpeg.exe")
    if candidate.exists():
        FFMPEG = str(candidate)
if not FFPROBE:
    candidate = Path("C:/Users/maste/AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-9.1-full_build/bin/ffprobe.exe")
    if candidate.exists():
        FFPROBE = str(candidate)

TIMEOUT = int(os.getenv("FFMPEG_TIMEOUT", "300"))


def _require_tools():
    if not FFMPEG or not FFPROBE:
        raise RuntimeError("ffmpeg/ffprobe not found")


def probe(path: str) -> dict:
    _require_tools()
    cmd = [FFPROBE, "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", path]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT)
    if out.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {out.stderr[:500]}")
    return json.loads(out.stdout)


def extract_audio(input_path: str, output_path: str, sample_rate: int = 16000, channels: int = 1) -> str:
    _require_tools()
    cmd = [FFMPEG, "-y", "-i", input_path, "-vn", "-acodec", "pcm_s16le",
           "-ar", str(sample_rate), "-ac", str(channels), output_path]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT)
    if out.returncode != 0:
        raise RuntimeError(f"audio extraction failed: {out.stderr[:500]}")
    return output_path


def thumbnail(input_path: str, output_path: str, timestamp: float = 1.0) -> str:
    _require_tools()
    cmd = [FFMPEG, "-y", "-ss", str(timestamp), "-i", input_path, "-frames:v", "1", "-q:v", "2", output_path]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT)
    if out.returncode != 0:
        raise RuntimeError(f"thumbnail failed: {out.stderr[:500]}")
    return output_path


def extract_frames_interval(input_path: str, output_dir: str, interval_seconds: float = 5.0, max_frames: int = 100) -> List[Tuple[str, float]]:
    _require_tools()
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    # use fps filter
    fps = 1.0 / max(interval_seconds, 0.1)
    pattern = str(Path(output_dir) / "frame_%04d.jpg")
    cmd = [FFMPEG, "-y", "-i", input_path, "-vf", f"fps={fps}", "-q:v", "2", pattern]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT)
    if out.returncode != 0:
        raise RuntimeError(f"frame extraction failed: {out.stderr[:500]}")
    # collect
    frames = sorted(Path(output_dir).glob("frame_*.jpg"))
    # limit
    frames = frames[:max_frames]
    result = []
    for idx, f in enumerate(frames):
        ts = idx * interval_seconds
        result.append((str(f), ts))
    return result


def extract_frames_timestamps(input_path: str, output_dir: str, timestamps: List[float]) -> List[Tuple[str, float]]:
    _require_tools()
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    result = []
    for i, ts in enumerate(timestamps):
        outp = str(Path(output_dir) / f"frame_ts_{i:04d}.jpg")
        cmd = [FFMPEG, "-y", "-ss", str(ts), "-i", input_path, "-frames:v", "1", "-q:v", "2", outp]
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT)
        if out.returncode == 0 and Path(outp).exists():
            result.append((outp, ts))
    return result


def scene_detect(input_path: str, threshold: float = 0.3, min_scene: float = 1.0) -> List[Tuple[float, float]]:
    _require_tools()
    # get duration
    info = probe(input_path)
    duration = float(info.get("format", {}).get("duration", 0) or 0)
    cmd = [FFMPEG, "-i", input_path, "-vf", f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT)
    text = out.stderr
    pts = [0.0]
    for m in re.finditer(r"pts_time:([\d.]+)", text):
        try:
            pts.append(float(m.group(1)))
        except ValueError:
            pass
    if duration > 0:
        pts.append(duration)
    # dedup and sort
    pts = sorted(set(round(p, 3) for p in pts))
    scenes = []
    for i in range(len(pts) - 1):
        s, e = pts[i], pts[i + 1]
        if e - s >= min_scene:
            scenes.append((s, e))
    if not scenes and duration > 0:
        scenes = [(0.0, duration)]
    return scenes
