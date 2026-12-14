"""Provider detection for local AI services (Ollama, ComfyUI)."""
from __future__ import annotations

import os

import httpx


def detect_ollama() -> dict:
    base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    try:
        r = httpx.get(f"{base}/api/tags", timeout=5)
        if r.status_code != 200:
            return {"provider": "ollama", "status": "NOT_CONFIGURED", "reason": f"HTTP {r.status_code}", "base_url": base}
        data = r.json()
        models = [m.get("name") for m in data.get("models", [])]
        return {"provider": "ollama", "status": "CONNECTED", "base_url": base, "models": models, "model_count": len(models)}
    except Exception as exc:
        return {"provider": "ollama", "status": "NOT_CONFIGURED", "reason": str(exc), "base_url": base}


def detect_comfyui() -> dict:
    base = os.getenv("COMFYUI_BASE_URL", "http://localhost:8188")
    try:
        r = httpx.get(f"{base}/system_stats", timeout=5)
        if r.status_code != 200:
            return {"provider": "comfyui", "status": "NOT_CONFIGURED", "reason": f"HTTP {r.status_code}", "base_url": base}
        data = r.json()
        return {"provider": "comfyui", "status": "CONNECTED", "base_url": base, "system_stats": data}
    except Exception as exc:
        return {"provider": "comfyui", "status": "NOT_CONFIGURED", "reason": str(exc), "base_url": base}


def detect_all_providers() -> dict:
    return {"ollama": detect_ollama(), "comfyui": detect_comfyui()}
