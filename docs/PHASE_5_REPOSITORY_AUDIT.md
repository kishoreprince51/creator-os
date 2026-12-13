# Phase 5 Repository Audit

## Existing
- FFmpeg 9.1, faster-whisper, Ollama, Windows SAPI.
- Media storage and media assets.
- Creator projects with generated assets and voiceovers.

## Plan
- Add editing models and migration.
- Implement timeline JSON state with tracks/clips/transitions/overlays/subtitles/audio.
- Implement FFmpeg render (concat + audio mix + subtitles burn optional).
- Render queue persists.
- QA via ffprobe.
- Editor UI basic.
- Tests with real media.
