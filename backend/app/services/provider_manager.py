"""Provider manager for local and optional remote generation."""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from app.services.video_engines import ADAPTERS


def _configured(env: str) -> bool:
    return bool(os.getenv(env))


def list_providers() -> List[Dict[str, Any]]:
    providers = []
    for name, adapter in ADAPTERS.items():
        providers.append({
            "name": name,
            "kind": adapter.kind,
            "local_available": adapter.package_available() and adapter.hardware_ok(),
            "remote_configured": _configured(adapter.remote_env),
            "remote_env": adapter.remote_env,
            "cost_mode": "free_local" if adapter.kind != "generative" else "user_configured_remote",
            "license": adapter.license,
            "commercial_use": adapter.commercial_use,
        })
    providers.append({
        "name": "local_ffmpeg",
        "kind": "production_fallback",
        "local_available": True,
        "remote_configured": False,
        "remote_env": "",
        "cost_mode": "free_local",
        "license": "LGPL/GPL tooling",
        "commercial_use": "ALLOWED",
    })
    return providers


def estimate_cost(provider: str, units: float, unit_cost: Optional[float] = None) -> Dict[str, Any]:
    if provider in ("local_ffmpeg", "shortdeck", "short_video_creator", "open_director"):
        return {"provider": provider, "estimated_cost": 0.0, "currency": "USD", "note": "Local/open-source path"}
    if unit_cost is None:
        return {"provider": provider, "estimated_cost": None, "currency": "USD", "note": "No user-configured price"}
    return {"provider": provider, "estimated_cost": round(units * unit_cost, 6), "currency": "USD", "note": "User estimate"}


def fallback_available() -> Dict[str, Any]:
    return {
        "available": True,
        "name": "local_ffmpeg_fallback",
        "description": "Use licensed stock footage, local voiceover, captions, and FFmpeg editing when generative AI is unavailable.",
        "requires_paid_api": False,
    }
