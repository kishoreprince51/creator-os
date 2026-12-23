# Integration Connectivity Report

Date: 2026-12-16

## Live checks

| Provider | Result | Evidence |
|---|---|---|
| Openverse | Connected | HTTP 200, 240 image results for `cat` |
| Wikimedia Commons | Blocked | HTTP 403 robot policy response, even with a User-Agent |
| Ollama | Available | `http://127.0.0.1:11434` responds |
| Whisper | Available | Tiny model cached; transcription completed in debug test |
| FFmpeg/FFprobe | Available | Media pipeline completed |
| Langfuse | Blocked | No credentials configured |
| YouTube | Blocked | No OAuth credentials configured |
| Instagram | Blocked | No OAuth credentials configured |
| R2/S3 | Not configured | No bucket or credentials configured |
| Redis | Optional | Not required for local startup |

## Notes

- The Openverse adapter returns license metadata.
- The Wikimedia adapter is implemented but not verified live.
- Publishing adapters fail closed when credentials are missing.
- No external test content was published.
