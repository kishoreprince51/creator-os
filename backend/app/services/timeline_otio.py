"""OpenTimelineIO adapter for Creator OS.

Creator OS keeps its own simple internal timeline representation. This adapter
converts between that representation and OpenTimelineIO so timelines can be
exchanged with vendor-neutral tools. OpenTimelineIO is optional: import works
without it, export falls back to a minimal OTIO-shaped JSON document.
"""
from __future__ import annotations

from typing import Any, Dict

TRACK_KIND_VIDEO = "Video"
TRACK_KIND_AUDIO = "Audio"


def capabilities() -> Dict[str, Any]:
    try:
        import opentimelineio as otio  # type: ignore

        return {"available": True, "license": "Apache-2.0",
                "version": getattr(otio, "__version__", "installed")}
    except Exception as exc:
        return {"available": False, "license": "Apache-2.0",
                "error": str(exc)[:200], "fallback": "compatible JSON"}


def _track_kind(kind: str):
    import opentimelineio as otio  # type: ignore

    return otio.schema.TrackKind.Audio if str(kind).lower().startswith("a") else otio.schema.TrackKind.Video


def export_otio(timeline: Dict[str, Any]) -> Dict[str, Any]:
    """Convert an internal timeline dict into an OTIO document.

    Internal shape:
      {"name": str, "fps": number,
       "tracks": [{"kind": "Video"|"Audio", "name": str,
                   "clips": [{"name": str, "media_reference": str,
                              "start": seconds, "duration": seconds}]}],
       "metadata": {...}}
    """
    fps = float(timeline.get("fps") or 30)
    try:
        import opentimelineio as otio  # type: ignore

        ot = otio.schema.Timeline(name=str(timeline.get("name") or "CreatorOS Timeline"))
        for track_def in timeline.get("tracks", []):
            track = otio.schema.Track(
                name=str(track_def.get("name") or track_def.get("kind") or "Track"),
                kind=_track_kind(track_def.get("kind", "Video")),
            )
            for clip_def in track_def.get("clips", []):
                start_s = float(clip_def.get("start", 0) or 0)
                dur_s = float(clip_def.get("duration", 0) or 0)
                source_range = otio.opentime.TimeRange(
                    start_time=otio.opentime.RationalTime(start_s * fps, fps),
                    duration=otio.opentime.RationalTime(dur_s * fps, fps),
                )
                clip = otio.schema.Clip(name=str(clip_def.get("name") or "clip"), source_range=source_range)
                ref = clip_def.get("media_reference") or clip_def.get("source_uri")
                if ref:
                    clip.media_reference = otio.schema.ExternalReference(target_url=str(ref))
                track.append(clip)
            ot.tracks.append(track)
        data = ot.to_json_dict()
        return {"status": "OK", "format": "otio", "engine": "opentimelineio", "otio": data}
    except Exception:
        # Minimal OTIO-shaped document so downstream tools still get a file.
        return {
            "status": "OK",
            "format": "otio-compatible",
            "engine": "fallback-json",
            "otio": {
                "OTIO_SCHEMA": "Timeline.1",
                "name": timeline.get("name", "CreatorOS Timeline"),
                "metadata": {"creatoros": timeline.get("metadata", {})},
                "tracks": {
                    "OTIO_SCHEMA": "Stack.1",
                    "children": [
                        {
                            "OTIO_SCHEMA": "Track.1",
                            "name": t.get("name", t.get("kind", "Track")),
                            "kind": t.get("kind", "Video"),
                            "children": [
                                {
                                    "OTIO_SCHEMA": "Clip.1",
                                    "name": c.get("name", "clip"),
                                    "source_range": {
                                        "OTIO_SCHEMA": "TimeRange.1",
                                        "start_time": {"OTIO_SCHEMA": "RationalTime.1", "rate": fps,
                                                       "value": float(c.get("start", 0) or 0) * fps},
                                        "duration": {"OTIO_SCHEMA": "RationalTime.1", "rate": fps,
                                                     "value": float(c.get("duration", 0) or 0) * fps},
                                    },
                                    "media_reference": {
                                        "OTIO_SCHEMA": "ExternalReference.1",
                                        "target_url": str(c.get("media_reference") or c.get("source_uri") or ""),
                                    },
                                }
                                for c in t.get("clips", [])
                            ],
                        }
                        for t in timeline.get("tracks", [])
                    ],
                },
            },
        }


def import_otio(document: Dict[str, Any]) -> Dict[str, Any]:
    """Convert an OTIO JSON dict into Creator OS's internal timeline dict."""
    try:
        import opentimelineio as otio  # type: ignore

        timeline = otio.schema.Timeline.from_json_dict(document)
        tracks = []
        for track in timeline.tracks:
            clips = []
            for item in track:
                clip: Dict[str, Any] = {"name": getattr(item, "name", "clip")}
                sr = getattr(item, "source_range", None)
                if sr is not None:
                    clip["start"] = sr.start_time.to_seconds()
                    clip["duration"] = sr.duration.to_seconds()
                ref = getattr(item, "media_reference", None)
                target = getattr(ref, "target_url", None) if ref is not None else None
                if target:
                    clip["media_reference"] = target
                clips.append(clip)
            tracks.append({
                "name": getattr(track, "name", "Track"),
                "kind": TRACK_KIND_AUDIO if str(getattr(track, "kind", "Video")).lower().startswith("a") else TRACK_KIND_VIDEO,
                "clips": clips,
            })
        return {"status": "OK", "engine": "opentimelineio",
                "timeline": {"name": getattr(timeline, "name", "Timeline"), "tracks": tracks}}
    except Exception as exc:
        # Accept fallback-shaped documents.
        try:
            stack = document.get("tracks", {})
            children = stack.get("children", []) if isinstance(stack, dict) else []
            tracks = []
            for track in children:
                clips = []
                for clip in track.get("children", []):
                    sr = clip.get("source_range", {})
                    start = sr.get("start_time", {})
                    dur = sr.get("duration", {})
                    rate = float(dur.get("rate") or start.get("rate") or 30)
                    clips.append({
                        "name": clip.get("name", "clip"),
                        "start": float(start.get("value", 0)) / rate if rate else 0,
                        "duration": float(dur.get("value", 0)) / rate if rate else 0,
                        "media_reference": (clip.get("media_reference") or {}).get("target_url", ""),
                    })
                tracks.append({"name": track.get("name", "Track"), "kind": track.get("kind", "Video"), "clips": clips})
            return {"status": "OK", "engine": "fallback-json",
                    "timeline": {"name": document.get("name", "Timeline"), "tracks": tracks}}
        except Exception:
            return {"status": "FAILED", "error": str(exc)[:300]}
