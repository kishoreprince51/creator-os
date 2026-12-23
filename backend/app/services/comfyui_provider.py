"""Optional ComfyUI remote worker adapter.

Provider-independent media generation. Disabled unless COMFYUI_URL is set to a
private/local worker. Never exposes worker management endpoints publicly and
never auto-bills. Creative generation is separate from deterministic FFmpeg
processing.
"""
from __future__ import annotations

import os
from typing import Any, Dict, Optional

import httpx


class ComfyUIProvider:
    name = "comfyui"
    category = "media-generation"
    capabilities = ["image-generation", "optional-video-generation", "reference-image-workflows"]

    def _base(self) -> Optional[str]:
        url = (os.getenv("COMFYUI_URL") or "").strip()
        return url.rstrip("/") if url else None

    def _headers(self) -> Dict[str, str]:
        key = (os.getenv("COMFYUI_API_KEY") or "").strip()
        return {"Authorization": f"Bearer {key}"} if key else {}

    def configured(self) -> bool:
        return self._base() is not None

    def health(self) -> Dict[str, Any]:
        base = self._base()
        if not base:
            return {"provider": "comfyui", "status": "NOT_CONFIGURED", "configured": False,
                    "detail": "Set COMFYUI_URL to a private worker URL to enable ComfyUI."}
        try:
            r = httpx.get(f"{base}/system_stats", headers=self._headers(), timeout=5.0)
            return {"provider": "comfyui", "status": "AVAILABLE" if r.status_code == 200 else f"HTTP_{r.status_code}",
                    "configured": True, "http_status": r.status_code}
        except Exception as exc:
            return {"provider": "comfyui", "status": "UNREACHABLE", "configured": True, "error": str(exc)[:200]}

    def submit_prompt(self, workflow: Dict[str, Any]) -> Dict[str, Any]:
        base = self._base()
        if not base:
            return {"status": "NOT_CONFIGURED", "error": "COMFYUI_URL is not set"}
        try:
            r = httpx.post(f"{base}/prompt", json={"prompt": workflow}, headers=self._headers(), timeout=30.0)
            if r.status_code >= 400:
                return {"status": "FAILED", "http_status": r.status_code, "error": r.text[:300]}
            data = r.json()
            return {"status": "QUEUED", "prompt_id": data.get("prompt_id")}
        except Exception as exc:
            return {"status": "FAILED", "error": str(exc)[:200]}

    def job_status(self, prompt_id: str) -> Dict[str, Any]:
        base = self._base()
        if not base:
            return {"status": "NOT_CONFIGURED", "error": "COMFYUI_URL is not set"}
        try:
            r = httpx.get(f"{base}/history/{prompt_id}", headers=self._headers(), timeout=15.0)
            if r.status_code >= 400:
                return {"status": "FAILED", "http_status": r.status_code}
            data = r.json()
            entry = data.get(prompt_id) if isinstance(data, dict) else None
            if not entry:
                return {"status": "RUNNING", "prompt_id": prompt_id}
            outputs = entry.get("outputs", {})
            return {"status": "COMPLETED", "prompt_id": prompt_id, "outputs": outputs}
        except Exception as exc:
            return {"status": "FAILED", "error": str(exc)[:200]}


comfyui_provider = ComfyUIProvider()
