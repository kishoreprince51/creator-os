"""Scene detection service (PySceneDetect first, FFmpeg fallback).

Exposes real scene boundaries, timestamps, segmentation, thumbnails and
metadata to the Video Creator Agent. Paths are validated inside the media
storage root.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from app.services import ffmpeg_service as ff
from app.services.ffmpeg_skill_adapter import _validate_path, _run_ffmpeg, _probe_file
from app.services.media_storage import storage_root


class SceneDetectionService:
    name = "scene_detection"

    def capabilities(self) -> Dict[str, Any]:
        try:
            import scenedetect  # type: ignore

            return {
                "available": True,
                "engine": "pyscenedetect",
                "version": getattr(scenedetect, "__version__", "installed"),
                "license": "BSD-3-Clause",
                "fallback": "ffmpeg",
                "thumbnail_generation": True,
            }
        except Exception as exc:
            return {
                "available": True,
                "engine": "ffmpeg",
                "pyscenedetect": False,
                "error": str(exc)[:200],
                "fallback": "ffmpeg",
                "thumbnail_generation": True,
            }

    def _thumbs(self, path: Path, scenes: List[Dict[str, Any]], max_thumbnails: int) -> None:
        root = storage_root().resolve()
        out_dir = (root / "scenes" / path.stem).resolve()
        for scene in scenes:
            if scene.get("index", 0) >= max_thumbnails:
                break
            mid = (scene["start"] + scene["end"]) / 2.0
            try:
                out_dir.mkdir(parents=True, exist_ok=True)
            except Exception:
                break
            thumb = out_dir / f"scene_{scene['index']:03d}.jpg"
            r = _run_ffmpeg(
                [ff.FFMPEG, "-y", "-ss", str(round(mid, 3)), "-i", str(path),
                 "-frames:v", "1", "-q:v", "2", str(thumb)],
                timeout=60,
            )
            if r.get("success") and thumb.exists():
                scene["thumbnail"] = thumb.relative_to(root).as_posix()

    def detect(self, input_path: str, threshold: float = 27.0, min_scene_len: int = 15,
               adaptive: bool = False, generate_thumbnails: bool = True,
               max_thumbnails: int = 12) -> Dict[str, Any]:
        try:
            p = _validate_path(input_path)
        except Exception as exc:
            return {"status": "FAILED", "operation": "scene_detect", "error": str(exc)}

        engine = "pyscenedetect"
        raw: List[Any] = []
        try:
            from scenedetect import AdaptiveDetector, ContentDetector, SceneManager, open_video  # type: ignore

            video = open_video(str(p))
            manager = SceneManager()
            if adaptive:
                detector = AdaptiveDetector()
            else:
                detector = ContentDetector(threshold=float(threshold), min_scene_len=int(min_scene_len))
            manager.add_detector(detector)
            manager.detect_scenes(video, show_progress=False)
            scene_list = manager.get_scene_list()
            raw = [(float(s.seconds), float(e.seconds)) for s, e in scene_list]
        except Exception as exc:
            engine = "ffmpeg"
            try:
                ff_threshold = float(threshold) / 100.0 if float(threshold) > 1.0 else float(threshold)
                raw = ff.scene_detect(str(p), threshold=ff_threshold, min_scene=max(0.1, float(min_scene_len) / 30.0))
            except Exception as exc2:
                return {
                    "status": "FAILED",
                    "operation": "scene_detect",
                    "error": f"PySceneDetect failed: {str(exc)[:200]}; FFmpeg fallback failed: {str(exc2)[:200]}",
                }

        # Ensure at least one scene using the real duration.
        if not raw:
            probe = _probe_file(p)
            duration = probe.get("duration") or 0
            if duration and duration > 0:
                raw = [(0.0, float(duration))]
            else:
                return {"status": "FAILED", "operation": "scene_detect", "error": "No scenes detected and duration unknown"}

        scenes: List[Dict[str, Any]] = []
        for i, (s, e) in enumerate(raw):
            s = round(float(s), 3)
            e = round(float(e), 3)
            if e <= s:
                continue
            scenes.append({"index": i, "start": s, "end": e, "duration": round(e - s, 3),
                           "midpoint": round((s + e) / 2.0, 3)})
        if not scenes:
            return {"status": "FAILED", "operation": "scene_detect", "error": "Scene list empty"}

        if generate_thumbnails:
            self._thumbs(p, scenes, max_thumbnails)

        root = storage_root().resolve()
        return {
            "status": "OK",
            "operation": "scene_detect",
            "engine": engine,
            "source": p.relative_to(root).as_posix(),
            "scene_count": len(scenes),
            "scenes": scenes,
            "threshold": threshold,
            "min_scene_len": min_scene_len,
            "adaptive": adaptive,
            "total_duration": round(sum(s["duration"] for s in scenes), 3),
        }


scene_detection_service = SceneDetectionService()
