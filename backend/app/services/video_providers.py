"""Pluggable video-generation provider registry.

Local providers: built-in faceless renderer (always available, zero cost) and
optional ComfyUI (real API: POST /prompt, GET /history, GET /view).
Cloud providers: Replicate (POST /v1/predictions or /v1/models/{owner}/{name}/predictions,
GET prediction, download output URL) and fal.ai queue (POST https://queue.fal.run/{model},
GET status, GET result). Both are called only when the user configures credentials,
a model id, an explicit price, and approves the estimated cost.

No provider is called automatically. No key is hardcoded. No result is simulated.
Official docs used:
- https://replicate.com/docs/reference/http
- https://fal.ai/docs/api-reference/inference-api/queue/status
- https://github.com/comfyanonymous/ComfyUI (server API /prompt, /history, /view)
"""
from __future__ import annotations

import base64
import json
import os
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import httpx


class ProviderCancelled(Exception):
    pass


class ProviderBlocked(Exception):
    pass


class ProviderFailed(Exception):
    pass


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


class VideoProvider:
    name = "base"
    type = "local"          # local | cloud
    modes: List[str] = []
    resolutions: List[str] = ["1920x1080", "1080x1920", "1080x1080"]
    aspect_ratios: List[str] = ["16:9", "9:16", "1:1"]
    duration_limits: Dict[str, float] = {"min": 1.0, "max": 5.0}
    license = "UNKNOWN"
    commercial_use = "UNKNOWN"
    notes = ""
    env_vars: List[str] = []

    def configured(self, mode: str) -> bool:
        return True

    def failure_reason(self, mode: str) -> Optional[str]:
        return None

    def status(self) -> str:
        return "AVAILABLE" if self.configured("faceless") or any(self.configured(m) for m in self.modes) else "NOT_CONFIGURED"

    def price_per_second(self, mode: str) -> Optional[float]:
        return 0.0 if self.type == "local" else None

    def estimate_cost(self, mode: str, duration_seconds: float) -> Dict[str, Any]:
        pps = self.price_per_second(mode)
        if pps is None:
            return {"provider": self.name, "currency": "USD", "estimated_cost": None,
                    "known": False, "note": "Price is not configured for this provider. Set its price env var before paid use."}
        return {"provider": self.name, "currency": "USD", "estimated_cost": round(pps * max(1.0, duration_seconds), 4),
                "known": True, "price_per_second": pps,
                "note": "Local execution costs nothing." if self.type == "local" else "User-configured unit price; verify with the provider."}

    def descriptor(self) -> Dict[str, Any]:
        configured_modes = [m for m in self.modes if self.configured(m)]
        reasons = {m: self.failure_reason(m) for m in self.modes if not self.configured(m)}
        available = bool(configured_modes)
        return {
            "name": self.name, "type": self.type, "modes": self.modes,
            "resolutions": self.resolutions, "aspect_ratios": self.aspect_ratios,
            "duration_limits": self.duration_limits,
            "estimated_cost_per_second": {m: self.price_per_second(m) for m in self.modes},
            "configured": available, "status": "READY" if available else ("BLOCKED_NOT_INSTALLED" if self.type == "local" else "NOT_CONFIGURED"),
            "available": available, "failure_reason": None if available else "; ".join(dict.fromkeys(str(v) for v in reasons.values() if v)) or "Provider is not configured.",
            "mode_status": {m: {"configured": self.configured(m), "reason": self.failure_reason(m)} for m in self.modes},
            "license": self.license, "commercial_use": self.commercial_use, "notes": self.notes,
            "env_vars": self.env_vars,
        }

    def generate(self, mode: str, prompt: str, params: Dict[str, Any], out_path: Path,
                 image_path: Optional[Path] = None,
                 is_cancelled: Optional[Callable[[], bool]] = None) -> Dict[str, Any]:
        raise ProviderBlocked(f"Provider {self.name} has no generation implementation")


class LocalFacelessProvider(VideoProvider):
    name = "local_faceless"
    type = "local"
    modes = ["faceless"]
    resolutions = ["1920x1080", "1080x1920", "1080x1080", "1280x720", "720x1280"]
    duration_limits = {"min": 3.0, "max": 600.0}
    license = "Built-in (Creator OS) on FFmpeg (LGPL/GPL tooling)"
    commercial_use = "ALLOWED"
    notes = "Free local faceless video: script, cards/images, voiceover/music, subtitles, FFmpeg render."
    env_vars = []

    def configured(self, mode: str) -> bool:
        return mode == "faceless"

    def failure_reason(self, mode: str) -> Optional[str]:
        return None if mode == "faceless" else "This provider only supports the faceless workflow."


class ComfyUIProvider(VideoProvider):
    name = "comfyui"
    type = "local"
    modes = ["text_to_video", "image_to_video"]
    resolutions = ["1280x720", "720x1280", "1024x576", "512x512"]
    duration_limits = {"min": 1.0, "max": 10.0}
    license = "GPL-3.0 (ComfyUI); model weights have separate licenses"
    commercial_use = "DEPENDS_ON_MODEL"
    notes = "Local ComfyUI server. Requires COMFYUI_URL plus workflow JSON templates with {{PROMPT}} and {{IMAGE}} placeholders."
    env_vars = ["COMFYUI_URL", "COMFYUI_API_KEY", "COMFYUI_T2V_WORKFLOW", "COMFYUI_I2V_WORKFLOW"]

    def _base(self) -> str:
        return _env("COMFYUI_URL").rstrip("/")

    def _workflow(self, mode: str) -> Optional[dict]:
        raw = _env("COMFYUI_T2V_WORKFLOW" if mode == "text_to_video" else "COMFYUI_I2V_WORKFLOW")
        if not raw:
            return None
        try:
            return json.loads(raw)
        except Exception:
            return None

    def configured(self, mode: str) -> bool:
        if mode not in self.modes:
            return False
        if not self._base():
            return False
        wf = self._workflow(mode)
        return isinstance(wf, dict) and len(wf) > 0

    def failure_reason(self, mode: str) -> Optional[str]:
        if mode not in self.modes:
            return "Unsupported mode for ComfyUI."
        if not self._base():
            return "COMFYUI_URL is not set."
        if self._workflow(mode) is None:
            return f"COMFYUI_{'T2V' if mode == 'text_to_video' else 'I2V'}_WORKFLOW is not set to a valid ComfyUI workflow JSON."
        return None

    def health(self) -> Dict[str, Any]:
        base = self._base()
        if not base:
            return {"status": "NOT_CONFIGURED", "reachable": False}
        try:
            headers = {"Authorization": f"Bearer {_env('COMFYUI_API_KEY')}"} if _env("COMFYUI_API_KEY") else {}
            r = httpx.get(f"{base}/system_stats", headers=headers, timeout=3.0)
            return {"status": "REACHABLE" if r.status_code == 200 else f"HTTP_{r.status_code}", "reachable": r.status_code == 200}
        except Exception as exc:
            return {"status": "UNREACHABLE", "reachable": False, "error": str(exc)[:160]}

    def generate(self, mode: str, prompt: str, params: Dict[str, Any], out_path: Path,
                 image_path: Optional[Path] = None,
                 is_cancelled: Optional[Callable[[], bool]] = None) -> Dict[str, Any]:
        if not self.configured(mode):
            raise ProviderBlocked(self.failure_reason(mode) or "ComfyUI is not configured")
        base = self._base()
        headers = {"Authorization": f"Bearer {_env('COMFYUI_API_KEY')}"} if _env("COMFYUI_API_KEY") else {}
        wf = self._workflow(mode) or {}
        if mode == "image_to_video" and image_path is not None:
            b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
            image_ref = f"data:image/png;base64,{b64}"
        else:
            image_ref = ""
        wf_text = json.dumps(wf).replace("{{PROMPT}}", json.dumps(prompt)[1:-1]).replace("{{IMAGE}}", image_ref)
        workflow = json.loads(wf_text)
        try:
            r = httpx.post(f"{base}/prompt", json={"prompt": workflow}, headers=headers, timeout=30)
            if r.status_code >= 400:
                raise ProviderFailed(f"ComfyUI /prompt HTTP {r.status_code}: {r.text[:200]}")
            prompt_id = r.json().get("prompt_id")
            if not prompt_id:
                raise ProviderFailed("ComfyUI returned no prompt_id")
            timeout = float(_env("VIDEO_PROVIDER_TIMEOUT_SECONDS", "300"))
            deadline = time.time() + timeout
            entry = None
            while time.time() < deadline:
                if is_cancelled and is_cancelled():
                    raise ProviderCancelled("Cancelled while waiting for ComfyUI")
                h = httpx.get(f"{base}/history/{prompt_id}", headers=headers, timeout=15)
                if h.status_code == 200:
                    data = h.json()
                    if isinstance(data, dict) and data.get(prompt_id):
                        entry = data[prompt_id]
                        break
                time.sleep(2)
            if not entry:
                raise ProviderFailed("ComfyUI job timed out")
            outputs = entry.get("outputs") or {}
            file_info = None
            for _node, node_out in outputs.items():
                for key in ("videos", "gifs", "images"):
                    for item in node_out.get(key, []) or []:
                        if item.get("filename"):
                            file_info = item
                            break
                    if file_info:
                        break
                if file_info:
                    break
            if not file_info:
                raise ProviderFailed("ComfyUI returned no output file")
            v = httpx.get(f"{base}/view", params={"filename": file_info["filename"],
                                                  "subfolder": file_info.get("subfolder", ""),
                                                  "type": file_info.get("type", "output")},
                          headers=headers, timeout=120)
            if v.status_code >= 400 or not v.content:
                raise ProviderFailed(f"ComfyUI /view HTTP {v.status_code}")
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(v.content)
            return {"status": "COMPLETED", "provider_job_id": prompt_id, "file": file_info.get("filename"),
                    "mode": mode, "bytes": len(v.content)}
        except (ProviderBlocked, ProviderFailed, ProviderCancelled):
            raise
        except Exception as exc:
            raise ProviderFailed(f"ComfyUI error: {str(exc)[:300]}")


class ReplicateProvider(VideoProvider):
    name = "replicate"
    type = "cloud"
    modes = ["text_to_video", "image_to_video"]
    resolutions = ["1920x1080", "1080x1920", "1280x720", "720x1280"]
    duration_limits = {"min": 1.0, "max": 10.0}
    license = "Commercial SaaS (Replicate); model licenses vary by model"
    commercial_use = "CHECK_MODEL_LICENSE"
    notes = "Cloud. Set REPLICATE_API_TOKEN and REPLICATE_T2V_MODEL / REPLICATE_I2V_MODEL (owner/name or owner/name:version). Paid per use; explicit approval required."
    env_vars = ["REPLICATE_API_TOKEN", "REPLICATE_T2V_MODEL", "REPLICATE_I2V_MODEL", "REPLICATE_PRICE_PER_SECOND_USD"]

    def _model(self, mode: str) -> str:
        return _env("REPLICATE_T2V_MODEL" if mode == "text_to_video" else "REPLICATE_I2V_MODEL") or _env("REPLICATE_VIDEO_MODEL")

    def configured(self, mode: str) -> bool:
        return mode in self.modes and bool(_env("REPLICATE_API_TOKEN")) and bool(self._model(mode))

    def failure_reason(self, mode: str) -> Optional[str]:
        if mode not in self.modes:
            return "Unsupported mode for Replicate."
        if not _env("REPLICATE_API_TOKEN"):
            return "REPLICATE_API_TOKEN is not set."
        if not self._model(mode):
            return f"REPLICATE_{'T2V' if mode == 'text_to_video' else 'I2V'}_MODEL is not set."
        return None

    def price_per_second(self, mode: str) -> Optional[float]:
        raw = _env("REPLICATE_PRICE_PER_SECOND_USD")
        try:
            return float(raw) if raw else None
        except ValueError:
            return None

    def health(self) -> Dict[str, Any]:
        if not _env("REPLICATE_API_TOKEN"):
            return {"status": "NOT_CONFIGURED", "reachable": False}
        try:
            r = httpx.get("https://api.replicate.com/v1/account", headers={"Authorization": f"Bearer {_env('REPLICATE_API_TOKEN')}"}, timeout=5)
            return {"status": "AUTHENTICATED" if r.status_code == 200 else f"HTTP_{r.status_code}", "reachable": r.status_code == 200}
        except Exception as exc:
            return {"status": "UNVERIFIED", "reachable": False, "error": str(exc)[:160]}

    def _input(self, mode: str, prompt: str, params: Dict[str, Any], image_path: Optional[Path]) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"prompt": prompt}
        if params.get("duration") is not None:
            payload["duration"] = params["duration"]
        if params.get("aspect_ratio"):
            payload["aspect_ratio"] = params["aspect_ratio"]
        if params.get("resolution"):
            payload["resolution"] = params["resolution"]
        extra = _env("REPLICATE_INPUT_JSON")
        if extra:
            try:
                payload.update(json.loads(extra))
            except Exception:
                pass
        if mode == "image_to_video" and image_path is not None:
            import mimetypes
            mime = mimetypes.guess_type(str(image_path))[0] or "image/png"
            payload[_env("REPLICATE_IMAGE_FIELD", "image")] = f"data:{mime};base64,{base64.b64encode(image_path.read_bytes()).decode('ascii')}"
        return payload

    def generate(self, mode: str, prompt: str, params: Dict[str, Any], out_path: Path,
                 image_path: Optional[Path] = None,
                 is_cancelled: Optional[Callable[[], bool]] = None) -> Dict[str, Any]:
        if not self.configured(mode):
            raise ProviderBlocked(self.failure_reason(mode) or "Replicate is not configured")
        token = _env("REPLICATE_API_TOKEN")
        model = self._model(mode)
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Prefer": "wait=30"}
        payload = {"input": self._input(mode, prompt, params, image_path)}
        try:
            if ":" in model:
                url = "https://api.replicate.com/v1/predictions"
                payload["version"] = model.split(":", 1)[1]
            else:
                url = f"https://api.replicate.com/v1/models/{model}/predictions"
            r = httpx.post(url, json=payload, headers=headers, timeout=45)
            if r.status_code == 402:
                raise ProviderFailed("Replicate: insufficient credit or billing required (HTTP 402).")
            if r.status_code == 429:
                raise ProviderFailed("Replicate rate limit reached (HTTP 429). Retry later.")
            if r.status_code >= 400:
                raise ProviderFailed(f"Replicate HTTP {r.status_code}: {r.text[:250]}")
            pred = r.json()
            get_url = (pred.get("urls") or {}).get("get")
            timeout = float(_env("VIDEO_PROVIDER_TIMEOUT_SECONDS", "600"))
            deadline = time.time() + timeout
            while pred.get("status") in ("starting", "processing") and time.time() < deadline:
                if is_cancelled and is_cancelled():
                    raise ProviderCancelled("Cancelled while waiting for Replicate")
                time.sleep(float(_env("VIDEO_PROVIDER_POLL_SECONDS", "5")))
                g = httpx.get(get_url or f"https://api.replicate.com/v1/predictions/{pred['id']}", headers=headers, timeout=30)
                if g.status_code >= 400:
                    raise ProviderFailed(f"Replicate poll HTTP {g.status_code}")
                pred = g.json()
            if pred.get("status") != "succeeded":
                if pred.get("status") in ("starting", "processing"):
                    raise ProviderFailed("Replicate prediction timed out")
                raise ProviderFailed(f"Replicate prediction {pred.get('status')}: {str(pred.get('error'))[:300]}")
            output = pred.get("output")
            urls = []
            def collect(v):
                if isinstance(v, str) and v.startswith("http"):
                    urls.append(v)
                elif isinstance(v, list):
                    for x in v:
                        collect(x)
                elif isinstance(v, dict):
                    for x in v.values():
                        collect(x)
            collect(output)
            if not urls:
                raise ProviderFailed("Replicate returned no output URL")
            dl = httpx.get(urls[0], headers={"Authorization": f"Bearer {token}"}, timeout=180, follow_redirects=True)
            if dl.status_code >= 400 or not dl.content:
                raise ProviderFailed(f"Replicate output download HTTP {dl.status_code}")
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(dl.content)
            return {"status": "COMPLETED", "provider_job_id": str(pred.get("id")), "prediction_url": get_url,
                    "output_url": urls[0], "bytes": len(dl.content), "raw": {"id": pred.get("id"), "status": pred.get("status")}}
        except (ProviderBlocked, ProviderFailed, ProviderCancelled):
            raise
        except Exception as exc:
            raise ProviderFailed(f"Replicate error: {str(exc)[:300]}")


class FalProvider(VideoProvider):
    name = "fal"
    type = "cloud"
    modes = ["text_to_video", "image_to_video"]
    resolutions = ["1920x1080", "1080x1920", "1280x720", "720x1280"]
    duration_limits = {"min": 1.0, "max": 10.0}
    license = "Commercial SaaS (fal.ai); model licenses vary by model"
    commercial_use = "CHECK_MODEL_LICENSE"
    notes = "Cloud. Set FAL_KEY and FAL_T2V_MODEL / FAL_I2V_MODEL (e.g. owner/app). Paid per use; explicit approval required."
    env_vars = ["FAL_KEY", "FAL_T2V_MODEL", "FAL_I2V_MODEL", "FAL_PRICE_PER_SECOND_USD"]

    def _model(self, mode: str) -> str:
        return _env("FAL_T2V_MODEL" if mode == "text_to_video" else "FAL_I2V_MODEL")

    def configured(self, mode: str) -> bool:
        return mode in self.modes and bool(_env("FAL_KEY")) and bool(self._model(mode))

    def failure_reason(self, mode: str) -> Optional[str]:
        if mode not in self.modes:
            return "Unsupported mode for fal."
        if not _env("FAL_KEY"):
            return "FAL_KEY is not set."
        if not self._model(mode):
            return f"FAL_{'T2V' if mode == 'text_to_video' else 'I2V'}_MODEL is not set."
        return None

    def price_per_second(self, mode: str) -> Optional[float]:
        raw = _env("FAL_PRICE_PER_SECOND_USD")
        try:
            return float(raw) if raw else None
        except ValueError:
            return None

    def health(self) -> Dict[str, Any]:
        return {"status": "CONFIGURED_UNVERIFIED" if _env("FAL_KEY") else "NOT_CONFIGURED", "reachable": None}

    def generate(self, mode: str, prompt: str, params: Dict[str, Any], out_path: Path,
                 image_path: Optional[Path] = None,
                 is_cancelled: Optional[Callable[[], bool]] = None) -> Dict[str, Any]:
        if not self.configured(mode):
            raise ProviderBlocked(self.failure_reason(mode) or "fal is not configured")
        model = self._model(mode).strip("/")
        headers = {"Authorization": f"Key {_env('FAL_KEY')}", "Content-Type": "application/json"}
        payload: Dict[str, Any] = {"prompt": prompt}
        if params.get("duration") is not None:
            payload["duration"] = params["duration"]
        if params.get("aspect_ratio"):
            payload["aspect_ratio"] = params["aspect_ratio"]
        if mode == "image_to_video" and image_path is not None:
            import mimetypes
            mime = mimetypes.guess_type(str(image_path))[0] or "image/png"
            payload["image_url"] = f"data:{mime};base64,{base64.b64encode(image_path.read_bytes()).decode('ascii')}"
        try:
            r = httpx.post(f"https://queue.fal.run/{model}", json=payload, headers=headers, timeout=45)
            if r.status_code == 401:
                raise ProviderFailed("fal authentication failed (401). Check FAL_KEY.")
            if r.status_code == 402:
                raise ProviderFailed("fal billing required (402).")
            if r.status_code == 429:
                raise ProviderFailed("fal rate limit reached (429). Retry later.")
            if r.status_code >= 400:
                raise ProviderFailed(f"fal HTTP {r.status_code}: {r.text[:250]}")
            data = r.json()
            request_id = data.get("request_id")
            status_url = data.get("status_url") or f"https://queue.fal.run/{model}/requests/{request_id}/status"
            result_url = data.get("response_url") or f"https://queue.fal.run/{model}/requests/{request_id}"
            timeout = float(_env("VIDEO_PROVIDER_TIMEOUT_SECONDS", "600"))
            deadline = time.time() + timeout
            status = data.get("status", "IN_QUEUE")
            while status not in ("COMPLETED",) and time.time() < deadline:
                if is_cancelled and is_cancelled():
                    raise ProviderCancelled("Cancelled while waiting for fal")
                time.sleep(float(_env("VIDEO_PROVIDER_POLL_SECONDS", "5")))
                s = httpx.get(status_url, headers=headers, timeout=30)
                if s.status_code >= 400:
                    raise ProviderFailed(f"fal status HTTP {s.status_code}")
                sd = s.json()
                status = sd.get("status", status)
                if status in ("FAILED", "ERROR"):
                    raise ProviderFailed(f"fal request failed: {str(sd)[:250]}")
            if status != "COMPLETED":
                raise ProviderFailed("fal request timed out")
            res = httpx.get(result_url, headers=headers, timeout=60)
            if res.status_code >= 400:
                raise ProviderFailed(f"fal result HTTP {res.status_code}")
            result = res.json()
            urls = []
            def find_video(v):
                if isinstance(v, dict):
                    for k, x in v.items():
                        if isinstance(x, str) and x.startswith("http") and (".mp4" in x or "video" in k.lower()):
                            urls.append(x)
                        else:
                            find_video(x)
                elif isinstance(v, list):
                    for x in v:
                        find_video(x)
            find_video(result)
            if not urls:
                raise ProviderFailed("fal result has no video URL")
            dl = httpx.get(urls[0], timeout=180, follow_redirects=True)
            if dl.status_code >= 400 or not dl.content:
                raise ProviderFailed(f"fal video download HTTP {dl.status_code}")
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(dl.content)
            return {"status": "COMPLETED", "provider_job_id": request_id, "output_url": urls[0],
                    "bytes": len(dl.content), "raw": {"request_id": request_id, "status": status}}
        except (ProviderBlocked, ProviderFailed, ProviderCancelled):
            raise
        except Exception as exc:
            raise ProviderFailed(f"fal error: {str(exc)[:300]}")


PROVIDERS: Dict[str, VideoProvider] = {p.name: p for p in [
    LocalFacelessProvider(), ComfyUIProvider(), ReplicateProvider(), FalProvider(),
]}


def get_provider(name: str) -> Optional[VideoProvider]:
    return PROVIDERS.get(name)


def list_providers() -> List[Dict[str, Any]]:
    return [p.descriptor() for p in PROVIDERS.values()]
