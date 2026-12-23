# Integration Status

Date: 2026-12-16

## 1. Summary

Core local services work. External publishing and several generation providers are blocked or not configured.

## 2. Integration table

| Integration | Status | Notes |
|---|---|---|
| Ollama LLM | AVAILABLE | Local model `qwen3:4b` |
| Windows SAPI TTS | AVAILABLE | Voiceover generation works |
| Whisper transcription | AVAILABLE | CPU fallback added for missing CUDA libraries |
| FFmpeg and FFprobe | AVAILABLE | Media metadata, audio, frames, scenes work |
| Research connectors | PARTIAL | Present; depends on network access |
| Redis | OPTIONAL | Used for health and optional queue support |
| Local storage | AVAILABLE | Default provider |
| S3-compatible storage | AVAILABLE | Provider abstraction present |
| Celery worker | PARTIAL | App and tasks exist; process isolation still limited |
| Video generation | NOT_CONFIGURED | No provider configured |
| Image generation | NOT_CONFIGURED | No provider configured |
| Music generation | NOT_CONFIGURED | No provider configured |
| Sound effects | NOT_CONFIGURED | No provider configured |
| OCR | NOT_CONFIGURED | No Tesseract or equivalent configured |
| Visual moderation | NOT_CONFIGURED | No provider configured |
| Audio moderation | NOT_CONFIGURED | No provider configured |
| YouTube publishing | BLOCKED_EXTERNAL | Missing OAuth app and credentials |
| Instagram publishing | BLOCKED_EXTERNAL | Missing OAuth app and credentials |
| TikTok | REMOVED | Removed from frontend, backend, tests, docs, and startup cleanup |
| C2PA signing | BLOCKED_EXTERNAL | Test signer only; production certificate missing |
| Analytics ingestion | PARTIAL | Depends on platform credentials |
| PDF export | AVAILABLE | Service and router present |

## 3. Blocked external items

- YouTube OAuth app and credentials.
- Instagram OAuth app and credentials.
- Production C2PA certificate.
- Paid LLM, video, music, or image providers if Boss approves them.

## 4. Not configured items

- OCR engine.
- Visual moderation provider.
- Audio moderation provider.
- Video generation provider.
- Image generation provider.
- Music generation provider.
- Sound effect generation provider.

## 5. Honest UI status

- Accounts page shows a not configured notice.
- No TikTok option is shown.
- Workflow blocked stages show the exact missing input.
- Creator generation jobs record `BLOCKED` status when no provider is configured.
