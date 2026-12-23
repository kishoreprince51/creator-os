"""OpenMontage adapter for Creator OS.

OpenMontage (https://github.com/OpenMontageInc/OpenMontage) is AGPL-3.0.
This adapter does NOT copy any AGPL code. It provides a modular interface
to OpenMontage's architectural concepts: production pipeline definitions,
storytelling/script development, scene planning, video editing workflows,
stitching, Remotion composition, HyperFrames motion graphics, WhisperX
transcription, subtitle synchronization, color grading, audio production,
production checkpoints, and review stages.

All implementations are native to Creator OS. OpenMontage is treated as
an architectural reference only.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.base import new_uuid
from app.services.media_storage import storage_root

# Pipeline stage definitions inspired by OpenMontage's 12 production pipelines
PIPELINE_STAGES = [
    {"id": "research", "name": "Research", "order": 1, "description": "Research and discovery of content sources and trends", "checkpoint": True},
    {"id": "script", "name": "Script", "order": 2, "description": "Script development and storytelling", "checkpoint": True},
    {"id": "storyboard", "name": "Storyboard", "order": 3, "description": "Scene planning and shot selection", "checkpoint": True},
    {"id": "asset_generation", "name": "Asset Generation", "order": 4, "description": "Generate or acquire visual and audio assets", "checkpoint": True},
    {"id": "voice_generation", "name": "Voice Generation", "order": 5, "description": "Generate narration and voiceover", "checkpoint": False},
    {"id": "scene_composition", "name": "Scene Composition", "order": 6, "description": "Compose scenes with characters, environments, and camera", "checkpoint": True},
    {"id": "ffmpeg_post", "name": "FFmpeg Post-production", "order": 7, "description": "Post-production: editing, stitching, color, audio mixing", "checkpoint": True},
    {"id": "technical_qa", "name": "Technical QA", "order": 8, "description": "Technical quality assurance: resolution, sync, corruption", "checkpoint": True},
    {"id": "compliance_qa", "name": "Compliance QA", "order": 9, "description": "Compliance and rights verification", "checkpoint": True},
    {"id": "boss_approval", "name": "Boss Approval", "order": 10, "description": "Explicit boss approval before publishing", "checkpoint": True},
    {"id": "publishing", "name": "Publishing", "order": 11, "description": "Publish to configured platforms", "checkpoint": True},
    {"id": "analytics", "name": "Analytics", "order": 12, "description": "Performance tracking and feedback", "checkpoint": False},
]

# Production pipeline templates
PIPELINE_TEMPLATES = {
    "explainer": {
        "name": "Explainer Video",
        "description": "Research-backed explainer with narration, visuals, and subtitles",
        "stages": ["research", "script", "storyboard", "asset_generation", "voice_generation", "scene_composition", "ffmpeg_post", "technical_qa", "compliance_qa", "boss_approval", "publishing", "analytics"],
        "render_engine": "remotion",
        "aspect_ratio": "16:9",
    },
    "shorts": {
        "name": "Shorts/Reels",
        "description": "Vertical short-form video for Shorts, Reels, TikTok",
        "stages": ["script", "storyboard", "asset_generation", "voice_generation", "scene_composition", "ffmpeg_post", "technical_qa", "compliance_qa", "boss_approval", "publishing"],
        "render_engine": "ffmpeg",
        "aspect_ratio": "9:16",
    },
    "documentary": {
        "name": "Documentary",
        "description": "Long-form documentary with research, interviews, and B-roll",
        "stages": ["research", "script", "storyboard", "asset_generation", "voice_generation", "scene_composition", "ffmpeg_post", "technical_qa", "compliance_qa", "boss_approval", "publishing", "analytics"],
        "render_engine": "ffmpeg",
        "aspect_ratio": "16:9",
    },
    "faceless": {
        "name": "Faceless Channel",
        "description": "Faceless video with stock footage, narration, and captions",
        "stages": ["research", "script", "storyboard", "asset_generation", "voice_generation", "scene_composition", "ffmpeg_post", "technical_qa", "compliance_qa", "boss_approval", "publishing"],
        "render_engine": "ffmpeg",
        "aspect_ratio": "9:16",
    },
}

# Remotion composition types (reference, not copied)
REMOTION_COMPOSITION_TYPES = {
    "text_cards": {"description": "Animated text cards with spring transitions", "requires": ["remotion"]},
    "data_viz": {"description": "Charts, stat cards, and data visualization", "requires": ["remotion", "d3"]},
    "ken_burns": {"description": "Ken Burns effect on still images", "requires": ["remotion"]},
    "slideshow": {"description": "Image slideshow with transitions", "requires": ["remotion"]},
}

# HyperFrames motion graphics types (reference, not copied)
HYPERFRAMES_TYPES = {
    "lower_third": {"description": "Lower third title overlay", "requires": ["hyperframes"]},
    "title_card": {"description": "Full-screen title card", "requires": ["hyperframes"]},
    "transition_wipe": {"description": "Wipe transition between scenes", "requires": ["hyperframes"]},
    "animated_counter": {"description": "Animated number counter", "requires": ["hyperframes"]},
}

# WhisperX transcription config (reference, not copied)
WHISPERX_CONFIG = {
    "model": "base",
    "language": "auto",
    "compute_type": "int8",
    "device": "cpu",
    "batch_size": 16,
    "vad_onset": 0.5,
    "vad_offset": 0.363,
}


class OpenMontageAdapter:
    """Adapter for OpenMontage architectural concepts.

    All implementations are native to Creator OS.
    OpenMontage (AGPL-3.0) is used as architectural reference only.
    """

    name = "openmontage"
    license = "AGPL-3.0 (reference only, no code copied)"

    def __init__(self):
        self._checkpoints: Dict[str, Dict[str, Any]] = {}

    def list_pipeline_stages(self) -> List[Dict[str, Any]]:
        """Return the production pipeline stage definitions."""
        return PIPELINE_STAGES

    def list_pipeline_templates(self) -> Dict[str, Any]:
        """Return available production pipeline templates."""
        return PIPELINE_TEMPLATES

    def get_pipeline_template(self, template_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific pipeline template."""
        return PIPELINE_TEMPLATES.get(template_id)

    def create_checkpoint(self, project_id: str, stage: str, state: Dict[str, Any]) -> Dict[str, Any]:
        """Create a production checkpoint at a given stage."""
        checkpoint_id = str(new_uuid())
        checkpoint = {
            "id": checkpoint_id,
            "project_id": project_id,
            "stage": stage,
            "state": state,
            "created_at": datetime.utcnow().isoformat(),
            "status": "SAVED",
        }
        self._checkpoints[checkpoint_id] = checkpoint
        return checkpoint

    def get_checkpoint(self, checkpoint_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a checkpoint."""
        return self._checkpoints.get(checkpoint_id)

    def list_checkpoints(self, project_id: str) -> List[Dict[str, Any]]:
        """List checkpoints for a project."""
        return [c for c in self._checkpoints.values() if c["project_id"] == project_id]

    def review_stage(self, stage: str, artifacts: Dict[str, Any]) -> Dict[str, Any]:
        """Review a production stage and return findings."""
        findings = []
        # Check required artifacts per stage
        stage_requirements = {
            "research": ["sources", "findings"],
            "script": ["script_text"],
            "storyboard": ["shots"],
            "asset_generation": ["assets"],
            "voice_generation": ["audio_assets"],
            "scene_composition": ["scenes", "characters"],
            "ffmpeg_post": ["edited_output"],
            "technical_qa": ["qa_report"],
            "compliance_qa": ["compliance_report"],
            "boss_approval": ["approval_decision"],
        }
        required = stage_requirements.get(stage, [])
        for req in required:
            if req not in artifacts or not artifacts.get(req):
                findings.append({"type": "MISSING_ARTIFACT", "field": req, "severity": "HIGH"})
        return {
            "stage": stage,
            "status": "PASS" if not findings else "FAIL",
            "findings": findings,
            "reviewed_at": datetime.utcnow().isoformat(),
        }

    def get_remotion_composition_types(self) -> Dict[str, Any]:
        """Return available Remotion composition types (reference)."""
        return REMOTION_COMPOSITION_TYPES

    def get_hyperframes_types(self) -> Dict[str, Any]:
        """Return available HyperFrames motion graphics types (reference)."""
        return HYPERFRAMES_TYPES

    def get_whisperx_config(self) -> Dict[str, Any]:
        """Return WhisperX transcription configuration (reference)."""
        return WHISPERX_CONFIG

    def color_grading_presets(self) -> Dict[str, Any]:
        """Return color grading presets for post-production."""
        return {
            "cinematic": {"contrast": 1.2, "saturation": 0.9, "brightness": -0.05, "hue": 0},
            "warm": {"contrast": 1.0, "saturation": 1.1, "brightness": 0.05, "hue": 10},
            "cool": {"contrast": 1.0, "saturation": 0.95, "brightness": 0.0, "hue": -10},
            "vintage": {"contrast": 0.9, "saturation": 0.8, "brightness": 0.02, "hue": 5},
            "documentary": {"contrast": 1.1, "saturation": 1.0, "brightness": 0.0, "hue": 0},
            "vibrant": {"contrast": 1.15, "saturation": 1.3, "brightness": 0.05, "hue": 0},
        }

    def audio_production_config(self) -> Dict[str, Any]:
        """Return audio production workflow configuration."""
        return {
            "voiceover": {"sample_rate": 16000, "channels": 1, "format": "wav"},
            "music": {"sample_rate": 44100, "channels": 2, "format": "mp3"},
            "sfx": {"sample_rate": 44100, "channels": 2, "format": "wav"},
            "mixing": {"target_lufs": -14.0, "peak_db": -1.0, "true_peak": -1.5},
            "ducking": {"music_reduction_db": -12, "attack_ms": 50, "release_ms": 200},
        }

    def subtitle_sync_config(self) -> Dict[str, Any]:
        """Return subtitle synchronization configuration."""
        return {
            "formats": ["srt", "vtt", "ass"],
            "max_chars_per_line": 42,
            "max_lines": 2,
            "min_duration_ms": 1000,
            "max_duration_ms": 6000,
            "lead_time_ms": 100,
            "trail_time_ms": 100,
        }

    def status(self) -> Dict[str, Any]:
        """Return adapter status."""
        return {
            "name": self.name,
            "license": self.license,
            "pipelines": len(PIPELINE_TEMPLATES),
            "stages": len(PIPELINE_STAGES),
            "remotion_types": len(REMOTION_COMPOSITION_TYPES),
            "hyperframes_types": len(HYPERFRAMES_TYPES),
            "checkpoints": len(self._checkpoints),
            "note": "OpenMontage is AGPL-3.0. No code copied. Architectural reference only.",
        }


openmontage_adapter = OpenMontageAdapter()
