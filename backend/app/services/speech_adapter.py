"""Unified speech-processing adapter.

Wraps faster-whisper when installed. Reports WhisperX, IndicVoice and OpenVoice
availability honestly. Never claims a voice output as production-quality when
the provider is not configured.
"""
from __future__ import annotations

import importlib.util
import os
from typing import Any, Dict, List, Optional

from app.services import transcription as _transcription


class SpeechAdapter:
    name = "speech"

    def capabilities(self) -> Dict[str, Any]:
        fw_installed = importlib.util.find_spec("faster_whisper") is not None
        wx_installed = importlib.util.find_spec("whisperx") is not None
        return {
            "faster_whisper": {
                "installed": fw_installed,
                "status": "AVAILABLE" if fw_installed else "NOT_INSTALLED",
                "model": os.getenv("WHISPER_MODEL", _transcription.MODEL_NAME),
                "compute_type": os.getenv("WHISPER_COMPUTE_TYPE", _transcription.COMPUTE_TYPE),
                "device": _transcription.DEVICE,
                "license": "MIT",
                "models": _transcription.get_capabilities().get("models", []),
            },
            "whisperx": {
                "installed": wx_installed,
                "status": "AVAILABLE" if wx_installed else "NOT_INSTALLED",
                "optional": True,
                "license": "BSD-2-Clause",
                "features": ["word-level alignment", "speaker diarization", "subtitle sync"],
                "note": "Optional. faster-whisper satisfies transcription; WhisperX adds alignment/diarization.",
            },
            "indic_voice": {
                "status": "NOT_CONFIGURED" if not os.getenv("INDIC_VOICE_ENDPOINT") else "CONFIGURED",
                "optional": True,
                "supported_languages": ["hi", "pa", "en"],
                "note": "Optional modular Indic TTS provider. Set INDIC_VOICE_ENDPOINT to enable.",
            },
            "openvoice": {
                "status": "NOT_CONFIGURED" if not os.getenv("OPENVOICE_ENDPOINT") else "CONFIGURED",
                "optional": True,
                "license": "MIT",
                "note": "Voice cloning is optional and requires explicit speaker authorization plus consent record.",
            },
            "srt_generation": {"available": True},
        }

    def transcribe(self, audio_path: str, language: Optional[str] = None) -> Dict[str, Any]:
        if importlib.util.find_spec("faster_whisper") is None:
            return {"status": "UNAVAILABLE", "provider": "faster_whisper",
                    "error": "faster-whisper is not installed. Install faster-whisper and a model to enable transcription."}
        try:
            result = _transcription.transcribe(audio_path, language=language)
            return {"status": "OK", "provider": "faster_whisper", "result": result}
        except Exception as exc:
            return {"status": "FAILED", "provider": "faster_whisper", "error": str(exc)[:400]}

    def srt_from_script(self, text: str, duration: float, max_chars: int = 80) -> Dict[str, Any]:
        """Create a timed SRT from script text when ASR is unavailable.

        Timing is split evenly across the declared duration. Marked as estimated.
        """
        text = (text or "").strip()
        if not text:
            return {"status": "FAILED", "error": "No text provided"}
        duration = float(duration or 0)
        if duration <= 0:
            return {"status": "FAILED", "error": "Duration must be greater than zero"}
        words = text.split()
        chunks: List[str] = []
        cur = ""
        for w in words:
            if len(cur) + len(w) + 1 > max_chars and cur:
                chunks.append(cur.strip())
                cur = w
            else:
                cur = (cur + " " + w).strip()
        if cur:
            chunks.append(cur.strip())
        step = duration / max(1, len(chunks))
        segments = []
        for i, chunk in enumerate(chunks):
            s = round(i * step, 3)
            e = round((i + 1) * step, 3)
            segments.append({"index": i, "start": s, "end": e, "text": chunk})
        srt = _transcription.export_srt(segments)
        return {"status": "OK", "method": "estimated", "segments": segments, "srt": srt,
                "note": "Timing is estimated by even split; use faster-whisper for aligned timing."}

    def write_srt(self, srt_text: str, storage_key: str) -> Dict[str, Any]:
        from app.services.media_storage import storage_root

        root = storage_root().resolve()
        target = (root / storage_key).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            return {"status": "FAILED", "error": "Path outside storage root"}
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(srt_text, encoding="utf-8")
        return {"status": "OK", "path": target.relative_to(root).as_posix(),
                "size_bytes": target.stat().st_size}


speech_adapter = SpeechAdapter()
