# PHASE 16 KNOWN LIMITATIONS

## BLOCKED_EXTERNAL
- Real platform publishing (YouTube/Instagram/TikTok): no OAuth apps or credentials.
- Production C2PA signer: no certificate provisioned.
- Visual/audio moderation: no provider configured.
- OCR: no engine configured.
- Malware scanning: no scanner configured.

## NEEDS_BOSS_APPROVAL
- Paid LLM/video/music providers.
- Paid cloud hosting/storage.
- Production deployment.
- Public verification pages.

## NOT_CONFIGURED
- OCR engine.
- Visual moderation model.
- Audio moderation beyond transcript.
- Speaker diarization model.

## DEFERRED_WITH_REASON
- Frontend lint baseline (460 errors) deferred; build passes.
- Playwright E2E deferred due to environment/time.
- SBOM generation deferred.
- Load testing deferred.
- Backup restore test deferred (scripts target PostgreSQL).

## IMPLEMENTED THIS PHASE
- Storage abstraction (local + S3).
- Real hardware detection.
- Ollama/ComfyUI detection.
- Celery app + job executor registry.
- Task progress/heartbeat + RETRY_WAIT/EXPIRED states.
- PDF export.
- Transcription auto GPU device.
- Render QA real black/frozen detection.

## Final Readiness
STAGING_ONLY
