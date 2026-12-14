import os
import json
import httpx

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
MODEL = os.getenv("OLLAMA_MODEL", "qwen3:4b")
FALLBACK_MODEL = os.getenv("OLLAMA_FALLBACK_MODEL", "qwen2.5-coder:1.5b")
TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "180"))
# When a fallback is configured, do not spend the full timeout on the first model.
ATTEMPT_TIMEOUT = min(TIMEOUT, 40) if FALLBACK_MODEL and FALLBACK_MODEL != MODEL else TIMEOUT


def health_check() -> dict:
    try:
        r = httpx.get(f"{OLLAMA_URL}/api/tags", timeout=10)
        models = [m.get("name") for m in r.json().get("models", [])] if r.status_code == 200 else []
        return {"available": r.status_code == 200, "url": OLLAMA_URL, "model": MODEL,
                "model_installed": MODEL in models, "models": models}
    except Exception as e:
        return {"available": False, "error": str(e), "url": OLLAMA_URL, "model": MODEL}


def _installed_models() -> list:
    try:
        r = httpx.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        return [m.get("name") for m in r.json().get("models", [])] if r.status_code == 200 else []
    except Exception:
        return []


def generate(prompt: str, model: str = None, system: str = None, json_mode: bool = False,
             max_tokens: int = 1200) -> str:
    m = model or MODEL
    payload = {"model": m, "prompt": prompt, "stream": False,
               "options": {"temperature": 0.4, "num_predict": max_tokens}}
    if system:
        payload["system"] = system
    if json_mode:
        payload["format"] = "json"
    try:
        r = httpx.post(f"{OLLAMA_URL}/api/generate", json=payload, timeout=ATTEMPT_TIMEOUT)
        r.raise_for_status()
        return r.json().get("response", "")
    except Exception:
        # A slow or missing primary model must not block production when a
        # measured, installed fallback exists. The fallback is never invented.
        if not model and FALLBACK_MODEL and FALLBACK_MODEL != m and FALLBACK_MODEL in _installed_models():
            payload["model"] = FALLBACK_MODEL
            r = httpx.post(f"{OLLAMA_URL}/api/generate", json=payload, timeout=TIMEOUT)
            r.raise_for_status()
            return r.json().get("response", "")
        raise


def _extract(text: str):
    for opener, closer in (("{", "}"), ("[", "]")):
        start = text.find(opener)
        end = text.rfind(closer)
        if start != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except Exception:
                continue
    return None


def generate_json(prompt: str, model: str = None, max_tokens: int = 1200, retries: int = 1) -> dict:
    """Ask the local model for JSON. Raises when the model returns no JSON,
    so callers can record a real failure instead of a fake result.

    A truncated answer is the usual cause of invalid JSON, so one retry is
    allowed with a larger token budget and a stricter instruction.
    """
    text = generate(prompt, model=model, json_mode=True, max_tokens=max_tokens)
    data = _extract(text)
    if data is not None:
        return data
    for _ in range(max(0, retries)):
        stricter = ("Return one complete, valid JSON object only. No prose, no markdown. "
                    "Keep every string short so the object fits.\n\n" + prompt)
        text = generate(stricter, model=model, json_mode=True, max_tokens=min(max_tokens * 2, 1600))
        data = _extract(text)
        if data is not None:
            return data
    raise ValueError("The local model did not return valid JSON.")
