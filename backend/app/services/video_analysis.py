from typing import Dict, List


def analyze(asset_id: str, transcript_text: str, scenes: List[dict], frames: List[dict]) -> Dict:
    observations = []
    for sc in scenes:
        observations.append({
            "type": "scene",
            "start": sc.get("start_time"),
            "end": sc.get("end_time"),
            "frame_id": sc.get("representative_frame_id"),
            "description": f"Scene from {sc.get('start_time')}s to {sc.get('end_time')}s",
            "confidence": sc.get("confidence"),
        })
    # transcript excerpt per scene (simple)
    for obs in observations:
        s, e = obs["start"] or 0, obs["end"] or 0
        # no precise segment mapping here; include overall transcript length
    return {
        "analysis_type": "video_analysis",
        "model_name": "creatoros-heuristic-analyzer",
        "model_version": "1.0",
        "observations": observations,
        "transcript_excerpt": (transcript_text or "")[:500],
        "frame_count": len(frames),
        "scene_count": len(scenes),
        "confidence": 0.3,
        "limitations": "Heuristic scene-boundary analysis only; no semantic object detection or person identification.",
    }
