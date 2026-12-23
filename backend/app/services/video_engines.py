"""Independent video-generation and production engine adapters.

No adapter fakes a successful render. Local adapters report a blocked state
when their package, model weights, or hardware are missing. Remote adapters
are only called when the user configures an endpoint.
"""
from __future__ import annotations

import importlib.util
import os
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional

from app.services.hardware import detect_all


@dataclass
class EngineDescriptor:
    name: str
    kind: str
    capabilities: List[str]
    license: str
    commercial_use: str
    min_vram_gb: float
    repository: str
    status: str
    note: str


class VideoEngineAdapter:
    name = "base"
    kind = "reference"
    capabilities: List[str] = []
    license = "UNKNOWN"
    commercial_use = "UNKNOWN"
    min_vram_gb = 0.0
    repository = ""
    package_names: List[str] = []
    remote_env = ""

    def remote_url(self) -> Optional[str]:
        return os.getenv(self.remote_env) or None

    def package_available(self) -> bool:
        return all(importlib.util.find_spec(p) is not None for p in self.package_names)

    def hardware_ok(self) -> bool:
        info = detect_all()
        gpu = info.get("gpu") or {}
        if not gpu.get("available"):
            return self.min_vram_gb == 0
        total = 0.0
        for g in gpu.get("gpus", []):
            raw = str(g.get("memory_total", "0"))
            try:
                total = max(total, float(raw.split()[0]) / 1024.0)
            except (ValueError, IndexError):
                pass
        return total >= self.min_vram_gb

    def health(self) -> Dict[str, Any]:
        url = self.remote_url()
        if url:
            return {"engine": self.name, "status": "REMOTE_CONFIGURED", "mode": "remote", "endpoint": url,
                    "note": "Remote endpoint is configured. A generation call is required to verify it."}
        if self.package_available() and self.hardware_ok():
            return {"engine": self.name, "status": "AVAILABLE", "mode": "local",
                    "note": "Package and hardware checks passed. Model weights are loaded at inference time."}
        if self.package_available() and not self.hardware_ok():
            return {"engine": self.name, "status": "BLOCKED_HARDWARE", "mode": "local",
                    "note": f"Requires at least {self.min_vram_gb} GB VRAM."}
        return {"engine": self.name, "status": "BLOCKED_NOT_INSTALLED", "mode": "local",
                "note": "Model package is not installed. Configure a remote endpoint or install it separately."}

    def descriptor(self) -> EngineDescriptor:
        h = self.health()
        return EngineDescriptor(name=self.name, kind=self.kind, capabilities=self.capabilities,
                                license=self.license, commercial_use=self.commercial_use,
                                min_vram_gb=self.min_vram_gb, repository=self.repository,
                                status=h["status"], note=h.get("note", ""))

    def generate(self, prompt: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        url = self.remote_url()
        if url:
            try:
                import httpx
                r = httpx.post(url, json={"prompt": prompt, "parameters": parameters}, timeout=60)
                r.raise_for_status()
                data = r.json() if r.content else {}
                return {"status": "COMPLETED", "mode": "remote", "response": data}
            except Exception as exc:
                return {"status": "FAILED", "mode": "remote", "error": str(exc)[:500]}
        if not self.package_available():
            return {"status": "BLOCKED_NOT_INSTALLED", "mode": "local",
                    "error": f"{self.name} is not installed. No generation was attempted."}
        if not self.hardware_ok():
            return {"status": "BLOCKED_HARDWARE", "mode": "local",
                    "error": f"{self.name} needs at least {self.min_vram_gb} GB VRAM."}
        return {"status": "BLOCKED_NOT_CONFIGURED", "mode": "local",
                "error": f"{self.name} package is present, but no verified local inference runner is configured."}


class HeliosAdapter(VideoEngineAdapter):
    name = "helios"
    kind = "generative"
    capabilities = ["text_to_video", "image_to_video", "video_to_video", "long_video"]
    license = "Apache-2.0"
    commercial_use = "ALLOWED"
    min_vram_gb = 24.0
    repository = "https://github.com/PKU-YuanGroup/Helios"
    package_names = ["diffusers", "torch"]
    remote_env = "HELIOS_REMOTE_URL"


class ConsisIDAdapter(VideoEngineAdapter):
    name = "consisid"
    kind = "generative"
    capabilities = ["character_consistent_text_to_video", "identity_preservation"]
    license = "Apache-2.0"
    commercial_use = "ALLOWED"
    min_vram_gb = 16.0
    repository = "https://github.com/PKU-YuanGroup/ConsisID"
    package_names = ["diffusers", "torch"]
    remote_env = "CONSISID_REMOTE_URL"


class ATASAdapter(VideoEngineAdapter):
    name = "atas"
    kind = "world_memory"
    capabilities = ["scene_memory", "event_memory", "cross_shot_continuity", "world_state"]
    license = "MIT"
    commercial_use = "ALLOWED"
    min_vram_gb = 16.0
    repository = "https://github.com/ziplab/ATAS"
    package_names = ["atas"]
    remote_env = "ATAS_REMOTE_URL"


class MoCoGANAdapter(VideoEngineAdapter):
    name = "mocogan"
    kind = "research"
    capabilities = ["motion_content_factorization", "research_only"]
    license = "NO LICENSE FILE"
    commercial_use = "NOT_ALLOWED_WITHOUT_PERMISSION"
    min_vram_gb = 2.0
    repository = "https://github.com/sergeytulyakov/mocogan"
    package_names = ["torch"]
    remote_env = "MOCOGAN_REMOTE_URL"


class ShortDeckAdapter(VideoEngineAdapter):
    name = "shortdeck"
    kind = "production_reference"
    capabilities = ["article_to_short_video", "script_to_video", "subtitles", "vertical_video"]
    license = "MIT"
    commercial_use = "ALLOWED"
    min_vram_gb = 0.0
    repository = "https://github.com/chenwr727/ShortDeck"
    package_names = []
    remote_env = "SHORTDECK_REMOTE_URL"


class ShortVideoCreatorAdapter(VideoEngineAdapter):
    name = "short_video_creator"
    kind = "production_reference"
    capabilities = ["existing_video_processing", "automatic_captions", "local_speech_processing"]
    license = "CC-BY-NC-SA-4.0"
    commercial_use = "NON_COMMERCIAL_ONLY"
    min_vram_gb = 0.0
    repository = "https://github.com/sw-aka/Short-Video-Creator"
    package_names = []
    remote_env = "SHORT_VIDEO_CREATOR_REMOTE_URL"


class OpenDirectorAdapter(VideoEngineAdapter):
    name = "open_director"
    kind = "director_reference"
    capabilities = ["director_pipeline", "storyboard", "character_design", "voice_and_bgm"]
    license = "LGPL-3.0"
    commercial_use = "ALLOWED_WITH_LGPL_OBLIGATIONS"
    min_vram_gb = 0.0
    repository = "https://github.com/seme-org/open-director"
    package_names = []
    remote_env = "OPEN_DIRECTOR_REMOTE_URL"


ADAPTERS: Dict[str, VideoEngineAdapter] = {
    a.name: a for a in [
        HeliosAdapter(), ConsisIDAdapter(), ATASAdapter(), MoCoGANAdapter(),
        ShortDeckAdapter(), ShortVideoCreatorAdapter(), OpenDirectorAdapter(),
    ]
}


def list_engines() -> List[Dict[str, Any]]:
    return [asdict(a.descriptor()) for a in ADAPTERS.values()]


def get_engine(name: str) -> Optional[VideoEngineAdapter]:
    return ADAPTERS.get(name)


def select_engine(capability: str, prefer: Optional[str] = None) -> Optional[VideoEngineAdapter]:
    if prefer and prefer in ADAPTERS:
        a = ADAPTERS[prefer]
        if capability in a.capabilities:
            return a
    for a in ADAPTERS.values():
        if capability in a.capabilities and a.health()["status"] in ("AVAILABLE", "REMOTE_CONFIGURED"):
            return a
    for a in ADAPTERS.values():
        if capability in a.capabilities:
            return a
    return None
