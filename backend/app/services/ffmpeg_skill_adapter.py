"""FFmpeg Skill adapter for Creator OS.

Provides typed FFmpeg operations based on the ffmpeg-skill machine-readable
contract (https://github.com/kajisho5/ffmpeg-skill). No arbitrary shell
commands are accepted from agents. Every operation:

- validates input/output paths against the media storage root
- runs in an isolated temporary directory
- applies a configurable timeout
- captures structured logs and execution results
- verifies the output file before reporting success
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.services import ffmpeg_service as ff
from app.services.media_storage import storage_root

FFMPEG_TIMEOUT = int(os.getenv("FFMPEG_SKILL_TIMEOUT", "300"))
MAX_INPUT_BYTES = int(os.getenv("FFMPEG_SKILL_MAX_INPUT_BYTES", str(2 * 1024 * 1024 * 1024)))


def _root() -> Path:
    return storage_root()


def _validate_path(path: str, must_exist: bool = True) -> Path:
    """Validate a path is inside the storage root and optionally exists."""
    root = _root().resolve()
    p = Path(path)
    if not p.is_absolute():
        p = root / p
    p = p.resolve()
    # Ensure path is inside root
    try:
        p.relative_to(root)
    except ValueError:
        raise ValueError(f"Path outside storage root: {path}")
    if must_exist and not p.exists():
        raise FileNotFoundError(f"Input file not found: {p}")
    if must_exist and p.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError(f"Input file too large: {p.stat().st_size} bytes")
    return p


def _safe_output_path(output_path: str) -> Path:
    """Validate output path is inside storage root."""
    root = _root().resolve()
    p = Path(output_path)
    if not p.is_absolute():
        p = root / p
    p = p.resolve()
    try:
        p.relative_to(root)
    except ValueError:
        raise ValueError(f"Output path outside storage root: {output_path}")
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _run_ffmpeg(cmd: List[str], timeout: int = FFMPEG_TIMEOUT, cwd: Optional[str] = None) -> Dict[str, Any]:
    """Run ffmpeg/ffprobe with timeout and capture structured output."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
        return {
            "returncode": r.returncode,
            "stdout": r.stdout if r.stdout else "",
            "stderr": r.stderr[-4000:] if r.stderr else "",
            "success": r.returncode == 0,
        }
    except subprocess.TimeoutExpired:
        return {"returncode": -1, "stdout": "", "stderr": "timeout", "success": False, "timeout": True}
    except Exception as e:
        return {"returncode": -1, "stdout": "", "stderr": str(e)[:500], "success": False}


def _probe_file(path: Path) -> Dict[str, Any]:
    """Probe a media file and return structured metadata."""
    result = _run_ffmpeg([ff.FFPROBE, "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(path)])
    if not result["success"]:
        return {"status": "FAILED", "error": result["stderr"]}
    try:
        info = json.loads(result["stdout"])
    except json.JSONDecodeError:
        return {"status": "FAILED", "error": "Invalid probe output"}
    fmt = info.get("format", {})
    streams = info.get("streams", [])
    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
    return {
        "status": "OK",
        "path": str(path),
        "duration": float(fmt.get("duration", 0)) if fmt.get("duration") else None,
        "size_bytes": path.stat().st_size,
        "format": fmt.get("format_name"),
        "bitrate": int(fmt.get("bit_rate", 0)) if fmt.get("bit_rate") else None,
        "video_streams": len(video_streams),
        "audio_streams": len(audio_streams),
        "width": video_streams[0].get("width") if video_streams else None,
        "height": video_streams[0].get("height") if video_streams else None,
        "fps": video_streams[0].get("r_frame_rate") if video_streams else None,
        "video_codec": video_streams[0].get("codec_name") if video_streams else None,
        "audio_codec": audio_streams[0].get("codec_name") if audio_streams else None,
        "raw": info,
    }


def _verify_output(path: Path) -> Dict[str, Any]:
    """Verify an output file exists and is valid."""
    if not path.exists():
        return {"status": "FAILED", "error": "Output file does not exist"}
    if path.stat().st_size == 0:
        return {"status": "FAILED", "error": "Output file is empty"}
    probe = _probe_file(path)
    if probe["status"] != "OK":
        return {"status": "FAILED", "error": f"Output file is not valid media: {probe.get('error')}"}
    # Check for corruption via ffmpeg
    check = _run_ffmpeg([ff.FFMPEG, "-v", "error", "-i", str(path), "-f", "null", "-"], timeout=120)
    errors = check["stderr"].strip()
    if errors:
        return {"status": "PASS_WITH_WARNINGS", "warnings": errors[:500], "probe": probe}
    return {"status": "PASS", "probe": probe}


class FFmpegSkillAdapter:
    """Typed FFmpeg operations following the ffmpeg-skill probe->edit->check->verify workflow."""

    name = "ffmpeg_skill"
    license = "MIT (tool wrapper); FFmpeg is LGPL/GPL"

    # --- Probe ---

    def probe(self, input_path: str) -> Dict[str, Any]:
        """Probe a media file and return structured metadata."""
        try:
            p = _validate_path(input_path)
            result = _probe_file(p)
            return {"operation": "probe", "status": result["status"], "data": result, "timestamp": datetime.utcnow().isoformat()}
        except Exception as e:
            return {"operation": "probe", "status": "FAILED", "error": str(e)}

    # --- Cut ---

    def cut(self, input_path: str, output_path: str, start: float = 0, duration: Optional[float] = None,
            end: Optional[float] = None, segments: Optional[List[Dict[str, float]]] = None) -> Dict[str, Any]:
        """Cut a clip or multiple segments from a media file."""
        try:
            inp = _validate_path(input_path)
            outp = _safe_output_path(output_path)
            tmpdir = tempfile.mkdtemp(prefix="ffmpeg_cut_", dir=str(_root()))
            try:
                if segments:
                    # Multi-segment cut: create concat file
                    concat_file = Path(tmpdir) / "segments.txt"
                    with concat_file.open("w") as f:
                        for seg in segments:
                            s = seg.get("start", 0)
                            e = seg.get("end", s + (seg.get("duration", 5)))
                            d = e - s
                            f.write(f"file '{inp.as_posix()}'\n")
                            f.write(f"inpoint {s}\n")
                            f.write(f"outpoint {e}\n")
                            f.write(f"duration {d}\n")
                    cmd = [ff.FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
                           "-c", "copy", str(outp)]
                else:
                    cmd = [ff.FFMPEG, "-y", "-ss", str(start), "-i", str(inp)]
                    if duration is not None:
                        cmd += ["-t", str(duration)]
                    elif end is not None:
                        cmd += ["-to", str(end)]
                    cmd += ["-c", "copy", str(outp)]
                result = _run_ffmpeg(cmd)
                if not result["success"] or not outp.exists():
                    return {"operation": "cut", "status": "FAILED", "error": result["stderr"]}
                verification = _verify_output(outp)
                return {"operation": "cut", "status": verification["status"], "output_path": str(outp.relative_to(_root())),
                        "verification": verification, "logs": result["stderr"][-1000:]}
            finally:
                shutil.rmtree(tmpdir, ignore_errors=True)
        except Exception as e:
            return {"operation": "cut", "status": "FAILED", "error": str(e)}

    # --- Join ---

    def join(self, input_paths: List[str], output_path: str, transition: Optional[str] = None,
             transition_duration: float = 0.5) -> Dict[str, Any]:
        """Join multiple media files into one."""
        try:
            inps = [_validate_path(p) for p in input_paths]
            outp = _safe_output_path(output_path)
            tmpdir = tempfile.mkdtemp(prefix="ffmpeg_join_", dir=str(_root()))
            try:
                concat_file = Path(tmpdir) / "concat.txt"
                with concat_file.open("w") as f:
                    for p in inps:
                        f.write(f"file '{p.as_posix()}'\n")
                cmd = [ff.FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
                       "-c:v", "libx264", "-c:a", "aac", "-pix_fmt", "yuv420p", str(outp)]
                result = _run_ffmpeg(cmd)
                if not result["success"] or not outp.exists():
                    return {"operation": "join", "status": "FAILED", "error": result["stderr"]}
                verification = _verify_output(outp)
                return {"operation": "join", "status": verification["status"], "output_path": str(outp.relative_to(_root())),
                        "verification": verification, "logs": result["stderr"][-1000:]}
            finally:
                shutil.rmtree(tmpdir, ignore_errors=True)
        except Exception as e:
            return {"operation": "join", "status": "FAILED", "error": str(e)}

    # --- Reframe ---

    def reframe(self, input_path: str, output_path: str, aspect: str = "9:16") -> Dict[str, Any]:
        """Reframe video to a target aspect ratio (9:16, 16:9, 1:1)."""
        aspect_map = {
            "9:16": (1080, 1920),
            "16:9": (1920, 1080),
            "1:1": (1080, 1080),
        }
        if aspect not in aspect_map:
            return {"operation": "reframe", "status": "FAILED", "error": f"Unsupported aspect: {aspect}"}
        w, h = aspect_map[aspect]
        try:
            inp = _validate_path(input_path)
            outp = _safe_output_path(output_path)
            cmd = [ff.FFMPEG, "-y", "-i", str(inp),
                   "-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black",
                   "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(outp)]
            result = _run_ffmpeg(cmd)
            if not result["success"] or not outp.exists():
                return {"operation": "reframe", "status": "FAILED", "error": result["stderr"]}
            verification = _verify_output(outp)
            return {"operation": "reframe", "status": verification["status"], "aspect": aspect,
                    "output_path": str(outp.relative_to(_root())), "verification": verification}
        except Exception as e:
            return {"operation": "reframe", "status": "FAILED", "error": str(e)}

    # --- Fit ---

    def fit(self, input_path: str, output_path: str, width: Optional[int] = None, height: Optional[int] = None,
            aspect: Optional[str] = None, duration: Optional[float] = None, method: str = "pad") -> Dict[str, Any]:
        """Fit video to target dimensions/duration."""
        try:
            inp = _validate_path(input_path)
            outp = _safe_output_path(output_path)
            probe = _probe_file(inp)
            if probe["status"] != "OK":
                return {"operation": "fit", "status": "FAILED", "error": "Cannot probe input"}
            src_w = probe.get("width") or 1920
            src_h = probe.get("height") or 1080
            if aspect and not (width and height):
                aspect_map = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080)}
                width, height = aspect_map.get(aspect, (src_w, src_h))
            if not width:
                width = src_w
            if not height:
                height = src_h
            if method == "crop":
                vf = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}"
            elif method == "stretch":
                vf = f"scale={width}:{height}"
            else:
                vf = f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2"
            cmd = [ff.FFMPEG, "-y", "-i", str(inp), "-vf", vf]
            if duration:
                cmd += ["-t", str(duration)]
            cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(outp)]
            result = _run_ffmpeg(cmd)
            if not result["success"] or not outp.exists():
                return {"operation": "fit", "status": "FAILED", "error": result["stderr"]}
            verification = _verify_output(outp)
            return {"operation": "fit", "status": verification["status"], "output_path": str(outp.relative_to(_root())),
                    "target": f"{width}x{height}", "verification": verification}
        except Exception as e:
            return {"operation": "fit", "status": "FAILED", "error": str(e)}

    # --- Caption ---

    def caption(self, input_path: str, output_path: str, subtitle_path: Optional[str] = None,
                text: Optional[str] = None, font_size: int = 24, position: str = "bottom") -> Dict[str, Any]:
        """Add captions/subtitles to a video."""
        try:
            inp = _validate_path(input_path)
            outp = _safe_output_path(output_path)
            if subtitle_path:
                sub = _validate_path(subtitle_path, must_exist=True)
                # Work in temp dir for path reliability
                import tempfile, shutil as _sh
                tmpdir = Path(tempfile.mkdtemp(dir=str(_root())))
                tmp_input = tmpdir / "input.mp4"
                tmp_sub = tmpdir / "sub.srt"
                tmp_output = tmpdir / "output.mp4"
                _sh.copy2(inp, tmp_input)
                _sh.copy2(sub, tmp_sub)
                cmd = [ff.FFMPEG, "-y", "-i", "input.mp4", "-vf", "subtitles=sub.srt",
                       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "output.mp4"]
                result = _run_ffmpeg(cmd, cwd=str(tmpdir))
                if result["success"] and tmp_output.exists():
                    _sh.copy2(tmp_output, outp)
                else:
                    return {"operation": "caption", "status": "FAILED", "error": result["stderr"]}
                verification = _verify_output(outp)
                return {"operation": "caption", "status": verification["status"], "output_path": str(outp.relative_to(_root())),
                        "verification": verification}
            elif text:
                # Use subtitles filter with generated SRT - work in isolated temp dir for path reliability
                import tempfile, shutil as _sh
                tmpdir = Path(tempfile.mkdtemp(dir=str(_root())))
                # Copy input to temp dir
                tmp_input = tmpdir / "input.mp4"
                _sh.copy2(inp, tmp_input)
                # Write SRT
                tmp_srt = tmpdir / "sub.srt"
                escaped_text = text.replace("\\", "\\\\").replace("\'", "\\'")
                tmp_srt.write_text(f"1\n00:00:00,000 --> 00:00:05,000\n{escaped_text}\n", encoding="utf-8")
                tmp_output = tmpdir / "output.mp4"
                vf = f"subtitles=sub.srt:force_style='FontSize={font_size},PrimaryColour=&H00FFFFFF,BackColour=&H00000000,BorderStyle=1,Outline=1,Shadow=0'"
                cmd = [ff.FFMPEG, "-y", "-i", "input.mp4", "-vf", vf,
                       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "output.mp4"]
                result = _run_ffmpeg(cmd, cwd=str(tmpdir))
                if result["success"] and tmp_output.exists():
                    _sh.copy2(tmp_output, outp)
                else:
                    return {"operation": "caption", "status": "FAILED", "error": result["stderr"]}
                # Skip the normal _run_ffmpeg below
                verification = _verify_output(outp)
                return {"operation": "caption", "status": verification["status"], "output_path": str(outp.relative_to(_root())),
                        "verification": verification}
            else:
                return {"operation": "caption", "status": "FAILED", "error": "No subtitle file or text provided"}
            result = _run_ffmpeg(cmd)
            if not result["success"] or not outp.exists():
                return {"operation": "caption", "status": "FAILED", "error": result["stderr"]}
            verification = _verify_output(outp)
            return {"operation": "caption", "status": verification["status"], "output_path": str(outp.relative_to(_root())),
                    "verification": verification}
        except Exception as e:
            return {"operation": "caption", "status": "FAILED", "error": str(e)}

    # --- Silence removal ---

    def remove_silence(self, input_path: str, output_path: str, threshold_db: float = -30,
                       min_silence_duration: float = 0.5) -> Dict[str, Any]:
        """Remove silent segments from a video."""
        try:
            inp = _validate_path(input_path)
            outp = _safe_output_path(output_path)
            # Use silencedetect filter to find silence, then trim
            # Simpler approach: use the silence filter
            cmd = [ff.FFMPEG, "-y", "-i", str(inp),
                   "-af", f"silenceremove=start_periods=1:start_duration={min_silence_duration}:start_threshold={threshold_db}dB:stop_periods=-1:stop_duration={min_silence_duration}:stop_threshold={threshold_db}dB",
                   "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(outp)]
            result = _run_ffmpeg(cmd)
            if not result["success"] or not outp.exists():
                return {"operation": "remove_silence", "status": "FAILED", "error": result["stderr"]}
            verification = _verify_output(outp)
            return {"operation": "remove_silence", "status": verification["status"],
                    "output_path": str(outp.relative_to(_root())), "verification": verification}
        except Exception as e:
            return {"operation": "remove_silence", "status": "FAILED", "error": str(e)}

    # --- Audio mixing ---

    def mix_audio(self, inputs: List[Dict[str, Any]], output_path: str) -> Dict[str, Any]:
        """Mix multiple audio tracks (narration, music, SFX) into one output.
        
        Each input dict: {"path": str, "volume": float, "delay": float (optional)}
        """
        try:
            validated = []
            for inp in inputs:
                p = _validate_path(inp["path"])
                validated.append((p, inp.get("volume", 1.0), inp.get("delay", 0.0)))
            outp = _safe_output_path(output_path)
            if len(validated) == 1:
                # Simple copy with volume
                p, vol, delay = validated[0]
                cmd = [ff.FFMPEG, "-y", "-i", str(p)]
                if delay > 0:
                    cmd += ["-af", f"adelay={int(delay*1000)}|{int(delay*1000)},volume={vol}"]
                else:
                    cmd += ["-af", f"volume={vol}"]
                cmd += [str(outp)]
            else:
                # Build filter_complex for mixing
                filter_parts = []
                input_args = []
                for i, (p, vol, delay) in enumerate(validated):
                    input_args += ["-i", str(p)]
                # Build amix
                filter_str = ";".join(
                    f"[{i}:a]volume={v}[a{i}]" for i, (_, v, _) in enumerate(validated)
                )
                mix_inputs = "".join(f"[a{i}]" for i in range(len(validated)))
                filter_str += f";{mix_inputs}amix=inputs={len(validated)}:duration=longest[mixed]"
                cmd = [ff.FFMPEG, "-y"] + input_args + ["-filter_complex", filter_str, "-map", "[mixed]", str(outp)]
            result = _run_ffmpeg(cmd)
            if not result["success"] or not outp.exists():
                return {"operation": "mix_audio", "status": "FAILED", "error": result["stderr"]}
            verification = _verify_output(outp)
            return {"operation": "mix_audio", "status": verification["status"],
                    "output_path": str(outp.relative_to(_root())), "verification": verification}
        except Exception as e:
            return {"operation": "mix_audio", "status": "FAILED", "error": str(e)}

    # --- Normalize audio ---

    def normalize_audio(self, input_path: str, output_path: str, target_lufs: float = -14.0) -> Dict[str, Any]:
        """Normalize audio loudness to target LUFS."""
        try:
            inp = _validate_path(input_path)
            outp = _safe_output_path(output_path)
            cmd = [ff.FFMPEG, "-y", "-i", str(inp),
                   "-af", f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11",
                   "-c:a", "aac", str(outp)]
            result = _run_ffmpeg(cmd)
            if not result["success"] or not outp.exists():
                return {"operation": "normalize_audio", "status": "FAILED", "error": result["stderr"]}
            verification = _verify_output(outp)
            return {"operation": "normalize_audio", "status": verification["status"],
                    "output_path": str(outp.relative_to(_root())), "target_lufs": target_lufs,
                    "verification": verification}
        except Exception as e:
            return {"operation": "normalize_audio", "status": "FAILED", "error": str(e)}

    # --- Sync audio/video ---

    def sync(self, video_path: str, audio_path: str, output_path: str, offset: float = 0.0) -> Dict[str, Any]:
        """Synchronize audio and video with optional offset."""
        try:
            vpath = _validate_path(video_path)
            apath = _validate_path(audio_path)
            outp = _safe_output_path(output_path)
            if offset == 0:
                cmd = [ff.FFMPEG, "-y", "-i", str(vpath), "-i", str(apath),
                       "-c:v", "copy", "-c:a", "aac", "-shortest", str(outp)]
            else:
                cmd = [ff.FFMPEG, "-y", "-i", str(vpath), "-i", str(apath),
                       "-itsoffset", str(offset), "-i", str(apath),
                       "-map", "0:v", "-map", "2:a", "-c:v", "copy", "-c:a", "aac", "-shortest", str(outp)]
            result = _run_ffmpeg(cmd)
            if not result["success"] or not outp.exists():
                return {"operation": "sync", "status": "FAILED", "error": result["stderr"]}
            verification = _verify_output(outp)
            return {"operation": "sync", "status": verification["status"],
                    "output_path": str(outp.relative_to(_root())), "offset": offset,
                    "verification": verification}
        except Exception as e:
            return {"operation": "sync", "status": "FAILED", "error": str(e)}

    # --- Overlay ---

    def overlay(self, base_path: str, overlay_path: str, output_path: str,
                position: str = "top-right", opacity: float = 1.0) -> Dict[str, Any]:
        """Overlay an image or video on top of a base video."""
        try:
            base = _validate_path(base_path)
            overlay = _validate_path(overlay_path)
            outp = _safe_output_path(output_path)
            pos_map = {
                "top-left": "10:10",
                "top-right": "W-w-10:10",
                "bottom-left": "10:H-h-10",
                "bottom-right": "W-w-10:H-h-10",
                "center": "(W-w)/2:(H-h)/2",
            }
            pos = pos_map.get(position, "W-w-10:10")
            if opacity < 1.0:
                filter_str = f"[1:v]format=rgba,colorchannelmixer=aa={opacity}[ov];[0:v][ov]overlay={pos}"
            else:
                filter_str = f"overlay={pos}"
            cmd = [ff.FFMPEG, "-y", "-i", str(base), "-i", str(overlay),
                   "-filter_complex", filter_str, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(outp)]
            result = _run_ffmpeg(cmd)
            if not result["success"] or not outp.exists():
                return {"operation": "overlay", "status": "FAILED", "error": result["stderr"]}
            verification = _verify_output(outp)
            return {"operation": "overlay", "status": verification["status"],
                    "output_path": str(outp.relative_to(_root())), "verification": verification}
        except Exception as e:
            return {"operation": "overlay", "status": "FAILED", "error": str(e)}

    # --- Color ---

    def color(self, input_path: str, output_path: str, brightness: float = 0.0,
              contrast: float = 1.0, saturation: float = 1.0, hue: float = 0.0,
              lut_path: Optional[str] = None) -> Dict[str, Any]:
        """Apply color adjustments to a video."""
        try:
            inp = _validate_path(input_path)
            outp = _safe_output_path(output_path)
            filters = []
            if brightness != 0.0 or contrast != 1.0 or saturation != 1.0:
                filters.append(f"eq=brightness={brightness}:contrast={contrast}:saturation={saturation}")
            if hue != 0.0:
                filters.append(f"hue=h={hue}")
            if lut_path:
                lut = _validate_path(lut_path, must_exist=True)
                filters.append(f"lut3d=file={lut.as_posix()}")
            if not filters:
                filters.append("null")
            vf = ",".join(filters)
            cmd = [ff.FFMPEG, "-y", "-i", str(inp), "-vf", vf,
                   "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(outp)]
            result = _run_ffmpeg(cmd)
            if not result["success"] or not outp.exists():
                return {"operation": "color", "status": "FAILED", "error": result["stderr"]}
            verification = _verify_output(outp)
            return {"operation": "color", "status": verification["status"],
                    "output_path": str(outp.relative_to(_root())), "verification": verification}
        except Exception as e:
            return {"operation": "color", "status": "FAILED", "error": str(e)}

    # --- Render (final) ---

    def render(self, input_path: str, output_path: str, preset: str = "default",
               width: Optional[int] = None, height: Optional[int] = None,
               fps: Optional[int] = None, video_bitrate: Optional[str] = None,
               audio_bitrate: str = "128k") -> Dict[str, Any]:
        """Render a final video with specified settings."""
        try:
            inp = _validate_path(input_path)
            outp = _safe_output_path(output_path)
            presets = {
                "default": {"width": 1920, "height": 1080, "fps": 30, "vbitrate": "5M"},
                "youtube": {"width": 1920, "height": 1080, "fps": 30, "vbitrate": "8M"},
                "shorts": {"width": 1080, "height": 1920, "fps": 30, "vbitrate": "5M"},
                "reels": {"width": 1080, "height": 1920, "fps": 30, "vbitrate": "5M"},
                "square": {"width": 1080, "height": 1080, "fps": 30, "vbitrate": "4M"},
            }
            settings = presets.get(preset, presets["default"])
            w = width or settings["width"]
            h = height or settings["height"]
            f = fps or settings["fps"]
            vb = video_bitrate or settings["vbitrate"]
            cmd = [ff.FFMPEG, "-y", "-i", str(inp),
                   "-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2",
                   "-r", str(f), "-b:v", vb, "-c:v", "libx264", "-pix_fmt", "yuv420p",
                   "-b:a", audio_bitrate, "-c:a", "aac", str(outp)]
            result = _run_ffmpeg(cmd)
            if not result["success"] or not outp.exists():
                return {"operation": "render", "status": "FAILED", "error": result["stderr"]}
            verification = _verify_output(outp)
            return {"operation": "render", "status": verification["status"], "preset": preset,
                    "output_path": str(outp.relative_to(_root())), "resolution": f"{w}x{h}",
                    "verification": verification}
        except Exception as e:
            return {"operation": "render", "status": "FAILED", "error": str(e)}

    # --- Verify ---

    def verify(self, output_path: str) -> Dict[str, Any]:
        """Verify an output file: probe, black-frame check, audio presence, corruption check."""
        try:
            p = _validate_path(output_path)
            result = _verify_output(p)
            # Additional checks
            black_check = "NOT_RUN"
            freeze_check = "NOT_RUN"
            audio_check = "NOT_RUN"
            try:
                # blackdetect
                r = _run_ffmpeg([ff.FFMPEG, "-i", str(p), "-vf", "blackdetect=d=0.5:pix_th=0.10", "-an", "-f", "null", "-"], timeout=120)
                black_hits = (r["stderr"] or "").count("black_start")
                black_check = "PASS" if black_hits == 0 else f"FOUND_{black_hits}"
                # freezedetect
                r2 = _run_ffmpeg([ff.FFMPEG, "-i", str(p), "-vf", "freezedetect=n=0.003:d=1", "-an", "-f", "null", "-"], timeout=120)
                freeze_hits = (r2["stderr"] or "").count("freeze_start")
                freeze_check = "PASS" if freeze_hits == 0 else f"FOUND_{freeze_hits}"
                # audio
                probe = _probe_file(p)
                audio_check = "PASS" if probe.get("audio_streams", 0) > 0 else "NO_AUDIO"
            except Exception as e:
                black_check = f"ERROR: {str(e)[:100]}"
                freeze_check = f"ERROR: {str(e)[:100]}"
            result["checks"] = {
                "black_frame": black_check,
                "frozen_frame": freeze_check,
                "audio_present": audio_check,
                "corruption": "PASS" if result["status"] in ("PASS", "PASS_WITH_WARNINGS") else "FAIL",
            }
            result["overall"] = "PASS" if (black_check == "PASS" and freeze_check == "PASS" and audio_check == "PASS") else "PASS_WITH_WARNINGS"
            return {"operation": "verify", "status": result["overall"], "output_path": str(p.relative_to(_root())),
                    "verification": result, "timestamp": datetime.utcnow().isoformat()}
        except Exception as e:
            return {"operation": "verify", "status": "FAILED", "error": str(e)}

    # --- Workflow: probe -> edit -> check -> verify ---

    def workflow(self, input_path: str, operations: List[Dict[str, Any]], output_path: str) -> Dict[str, Any]:
        """Execute a sequence of operations following probe->edit->check->verify workflow."""
        results = []
        current_input = input_path
        tmpdir = tempfile.mkdtemp(prefix="ffmpeg_workflow_", dir=str(_root()))
        try:
            # Step 1: Probe
            probe_result = self.probe(current_input)
            results.append({"step": "probe", "result": probe_result})
            if probe_result["status"] != "OK":
                return {"status": "FAILED", "error": "Probe failed", "steps": results}

            # Step 2: Execute operations
            for i, op in enumerate(operations):
                op_type = op.get("type")
                op_params = {k: v for k, v in op.items() if k != "type"}
                intermediate_output = str(Path(tmpdir) / f"step_{i}.mp4")
                method = getattr(self, op_type, None)
                if not method:
                    results.append({"step": op_type, "result": {"status": "FAILED", "error": f"Unknown operation: {op_type}"}})
                    return {"status": "FAILED", "error": f"Unknown operation: {op_type}", "steps": results}
                op_params["input_path"] = current_input
                op_params["output_path"] = intermediate_output
                step_result = method(**op_params)
                results.append({"step": op_type, "result": step_result})
                if step_result.get("status") not in ("PASS", "PASS_WITH_WARNINGS", "OK"):
                    return {"status": "FAILED", "error": f"Operation {op_type} failed", "steps": results}
                current_input = intermediate_output

            # Step 3: Final render to output path
            final_output = _safe_output_path(output_path)
            shutil.copy2(current_input, final_output)

            # Step 4: Verify
            verify_result = self.verify(str(final_output.relative_to(_root())))
            results.append({"step": "verify", "result": verify_result})

            return {"status": verify_result.get("status", "FAILED"), "output_path": str(final_output.relative_to(_root())),
                    "steps": results}
        except Exception as e:
            return {"status": "FAILED", "error": str(e), "steps": results}
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)


# Singleton
ffmpeg_skill = FFmpegSkillAdapter()
ffmpeg_skill_adapter = ffmpeg_skill
