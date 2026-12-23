"""Universal integration provider registry.

The registry keeps provider metadata and health checks out of agent business
logic. Adapters return status without exposing credentials.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional


@dataclass
class ProviderDescriptor:
    name: str
    category: str
    capabilities: List[str]
    auth_type: str
    docs: str
    free_tier: str
    configured: bool
    status: str


class BaseProviderAdapter:
    name: str = "base"
    category: str = "unknown"
    capabilities: List[str] = []
    auth_type: str = "none"
    docs: str = ""
    free_tier: str = "unknown"

    def configured(self) -> bool:
        return True

    def health_check(self) -> Dict[str, Any]:
        return {"provider": self.name, "status": "UNKNOWN"}

    def descriptor(self) -> ProviderDescriptor:
        return ProviderDescriptor(
            name=self.name,
            category=self.category,
            capabilities=self.capabilities,
            auth_type=self.auth_type,
            docs=self.docs,
            free_tier=self.free_tier,
            configured=self.configured(),
            status=self.health_check().get("status", "UNKNOWN"),
        )


REGISTRY: Dict[str, BaseProviderAdapter] = {}


def register(adapter: BaseProviderAdapter) -> None:
    REGISTRY[adapter.name] = adapter


def list_providers() -> List[Dict[str, Any]]:
    return [asdict(a.descriptor()) for a in REGISTRY.values()]


def get_provider(name: str) -> Optional[BaseProviderAdapter]:
    return REGISTRY.get(name)


import os


class OpenverseProvider(BaseProviderAdapter):
    name = "openverse"
    category = "media-discovery"
    capabilities = ["image-search", "audio-search", "license-metadata"]
    auth_type = "api-key-optional"
    docs = "https://api.openverse.org/v1/"
    free_tier = "rate-limited"

    def health_check(self):
        return {"provider": self.name, "status": "AVAILABLE"}


class WikimediaCommonsProvider(BaseProviderAdapter):
    name = "wikimedia_commons"
    category = "media-discovery"
    capabilities = ["image-search", "license-metadata"]
    auth_type = "none"
    docs = "https://commons.wikimedia.org/wiki/Commons:API"
    free_tier = "public"

    def health_check(self):
        return {"provider": self.name, "status": "AVAILABLE"}


class StorageProviderAdapter(BaseProviderAdapter):
    name = "storage"
    category = "storage"
    capabilities = ["upload", "download", "signed-url"]
    auth_type = "credentials"
    docs = "https://developers.cloudflare.com/r2/"
    free_tier = "10 GB-month"

    def configured(self):
        return True

    def health_check(self):
        from app.services.storage import get_storage_provider
        return get_storage_provider().health_check()


class ObservabilityProvider(BaseProviderAdapter):
    name = "observability"
    category = "observability"
    capabilities = ["tracing", "agent-events"]
    auth_type = "api-key-optional"
    docs = "https://langfuse.com/docs"
    free_tier = "optional"

    def configured(self):
        return bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))

    def health_check(self):
        from app.services.observability import observability
        return observability.health()


class SceneDetectionProvider(BaseProviderAdapter):
    name = "scene_detection"
    category = "media-processing"
    capabilities = ["scene-boundaries", "scene-thumbnails"]
    auth_type = "none"
    docs = "https://github.com/Breakthrough/PySceneDetect"
    free_tier = "local"

    def health_check(self):
        from app.services.scene_detection_service import scene_detection_service
        return scene_detection_service.capabilities()


class TimelineOTIOProvider(BaseProviderAdapter):
    name = "opentimelineio"
    category = "media-processing"
    capabilities = ["timeline-export", "timeline-import"]
    auth_type = "none"
    docs = "https://github.com/AcademySoftwareFoundation/OpenTimelineIO"
    free_tier = "local"

    def health_check(self):
        from app.services.timeline_otio import capabilities
        return capabilities()


class SpeechProvider(BaseProviderAdapter):
    name = "speech"
    category = "speech"
    capabilities = ["transcription", "subtitle-generation", "language-detection"]
    auth_type = "none"
    docs = "https://github.com/SYSTRAN/faster-whisper"
    free_tier = "local"

    def health_check(self):
        from app.services.speech_adapter import speech_adapter
        caps = speech_adapter.capabilities()
        return {"provider": self.name, "status": caps["faster_whisper"]["status"], "capabilities": caps}


class ComfyUIProviderAdapter(BaseProviderAdapter):
    name = "comfyui"
    category = "media-generation"
    capabilities = ["image-generation", "optional-video-generation"]
    auth_type = "optional-api-key"
    docs = "https://github.com/Comfy-Org/ComfyUI"
    free_tier = "local/self-hosted"

    def configured(self):
        from app.services.comfyui_provider import comfyui_provider
        return comfyui_provider.configured()

    def health_check(self):
        from app.services.comfyui_provider import comfyui_provider
        return comfyui_provider.health()


def register_defaults() -> None:
    for adapter in (OpenverseProvider(), WikimediaCommonsProvider(), StorageProviderAdapter(),
                    ObservabilityProvider(), SceneDetectionProvider(), TimelineOTIOProvider(),
                    SpeechProvider(), ComfyUIProviderAdapter()):
        register(adapter)


def health_all() -> List[Dict[str, Any]]:
    return [a.health_check() for a in REGISTRY.values()]
