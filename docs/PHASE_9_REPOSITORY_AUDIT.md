# Phase 9 Repository Audit

## Existing
- Phase 4 creator projects, scripts, storyboards, generation providers/models, GenerationJob, GeneratedAsset, AudioGenerationJob.
- Voiceover via Windows SAPI works.
- Video/image/music/SFX providers are NOT_CONFIGURED.
- Phase 7 model registry/routing exists but not wired to generation.
- Phase 8 scripts exist as separate records.

## Plan
- Add production project/scene/spec/job/asset tables.
- Reuse voiceover service for real TTS.
- Mark video/image/music/SFX NOT_CONFIGURED honestly.
- Add safety gate on prompts.
- Add handover to Phase 5.
