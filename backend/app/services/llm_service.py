import os
import json
import httpx

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
MODEL = os.getenv("OLLAMA_MODEL", "qwen3:4b")


def health_check() -> dict:
    try:
        r = httpx.get(f"{OLLAMA_URL}/api/tags", timeout=10)
        return {"available": r.status_code == 200, "url": OLLAMA_URL, "model": MODEL}
    except Exception as e:
        return {"available": False, "error": str(e)}


def generate(prompt: str, model: str = None, system: str = None) -> str:
    m = model or MODEL
    payload = {"model": m, "prompt": prompt, "stream": False}
    if system:
        payload["system"] = system
    r = httpx.post(f"{OLLAMA_URL}/api/generate", json=payload, timeout=300)
    r.raise_for_status()
    return r.json().get("response", "")


def generate_json(prompt: str, model: str = None) -> dict:
    text = generate(prompt, model=model)
    # extract first JSON object/array
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1:
        try:
            return json.loads(text[start:end + 1])
        except Exception:
            pass
    start = text.find("[")
    end = text.rfind("]")
    if start != -1 and end != -1:
        try:
            return json.loads(text[start:end + 1])
        except Exception:
            pass
    return {"raw": text}
