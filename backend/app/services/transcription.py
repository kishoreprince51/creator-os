import os
from pathlib import Path
from typing import Optional, Dict, List

MODEL_NAME = os.getenv("WHISPER_MODEL", "tiny")
COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")
_device_env = os.getenv("WHISPER_DEVICE", "auto")
if _device_env == "auto":
    try:
        import ctranslate2
        if ctranslate2.get_cuda_device_count() > 0:
            DEVICE = "cuda"
        else:
            DEVICE = "cpu"
    except Exception:
        DEVICE = "cpu"
else:
    DEVICE = _device_env


def _load_model():
    from faster_whisper import WhisperModel
    try:
        return WhisperModel(MODEL_NAME, device=DEVICE, compute_type=COMPUTE_TYPE), DEVICE
    except Exception:
        # A CUDA device can exist while its runtime libraries are missing.
        # Fall back to CPU instead of failing the whole transcription.
        if DEVICE == "cuda":
            return WhisperModel(MODEL_NAME, device="cpu", compute_type="int8"), "cpu"
        raise


def health_check() -> dict:
    try:
        _model, device = _load_model()
        return {"available": True, "model": MODEL_NAME, "device": device}
    except Exception as e:
        return {"available": False, "error": str(e)}


def get_capabilities() -> dict:
    return {
        "provider": "faster-whisper",
        "models": ["tiny", "base", "small", "medium", "large-v3"],
        "languages": "auto",
        "word_timestamps": True,
        "speaker_diarization": False,
    }


def _run(model, audio_path: str, kwargs: dict):
    segments, info = model.transcribe(audio_path, **kwargs)
    seg_list = []
    full = []
    for i, s in enumerate(segments):
        words = []
        if s.words:
            for w in s.words:
                words.append({"start": w.start, "end": w.end, "word": w.word, "probability": w.probability})
        seg_list.append({
            "index": i,
            "start": float(s.start),
            "end": float(s.end),
            "text": s.text.strip(),
            "words": words,
        })
        full.append(s.text.strip())
    return seg_list, full, info


def transcribe(audio_path: str, language: Optional[str] = None) -> Dict:
    kwargs = {"beam_size": 5, "vad_filter": True}
    if language and language != "auto":
        kwargs["language"] = language
    try:
        model, _device = _load_model()
        seg_list, full, info = _run(model, audio_path, kwargs)
    except Exception:
        # CUDA libraries can be missing even when a GPU is detected. The error
        # can appear only when the model starts to run, so retry on CPU here.
        if DEVICE != "cuda":
            raise
        from faster_whisper import WhisperModel
        model = WhisperModel(MODEL_NAME, device="cpu", compute_type="int8")
        seg_list, full, info = _run(model, audio_path, kwargs)
    return {
        "model_name": "faster-whisper",
        "model_version": MODEL_NAME,
        "language": getattr(info, "language", None),
        "language_probability": getattr(info, "language_probability", None),
        "segments": seg_list,
        "full_text": " ".join(full).strip(),
    }


def export_srt(segments: List[dict]) -> str:
    def fmt(t):
        h = int(t // 3600); m = int((t % 3600) // 60); s = int(t % 60); ms = int((t - int(t)) * 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    out = []
    for i, seg in enumerate(segments, 1):
        out.append(str(i))
        out.append(f"{fmt(seg['start'])} --> {fmt(seg['end'])}")
        out.append(seg["text"])
        out.append("")
    return "\n".join(out)


def export_vtt(segments: List[dict]) -> str:
    def fmt(t):
        h = int(t // 3600); m = int((t % 3600) // 60); s = int(t % 60); ms = int((t - int(t)) * 1000)
        return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"
    out = ["WEBVTT", ""]
    for seg in segments:
        out.append(f"{fmt(seg['start'])} --> {fmt(seg['end'])}")
        out.append(seg["text"])
        out.append("")
    return "\n".join(out)
