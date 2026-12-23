# Autonomous Content Production and Auto-Publishing

The Manager Agent runs one durable cycle end to end:

RESEARCH → STRATEGY → SCRIPT → STORYBOARD → GENERATION → AUDIO → SUBTITLES
→ EDITING/RENDER → QA + COMPLIANCE → AUTO-PUBLISH → ANALYTICS → MEMORY → BOSS REPORT

Every stage writes `key`, `status`, `started_at`, `completed_at`, `attempts`, `log` and `error`
to `AutomationCycle.stages`. Artifacts (research report, script, storyboard, scene cards, audio,
subtitles, rendered video, QA record, publish results, memory updates) are stored on the cycle
with storage references.

## Pieces

| Area | File |
| --- | --- |
| Models | `backend/app/models/automation.py` |
| Orchestration | `backend/app/services/autonomous_pipeline.py` |
| Topic selection / calendar | `backend/app/services/strategy.py` |
| QA + compliance gate | `backend/app/services/qa_gate.py` |
| Memory | `backend/app/services/memory_service.py` |
| Official API adapters | `backend/app/services/publishing_adapters.py` |
| API | `backend/app/routers/automation.py` (`/api/v1/automation/...`) |
| UI | `frontend/src/app/(app)/automation/page.tsx` |

Existing services are reused, not duplicated: `release` (clearance and authorization),
`publishing` (campaign, job, upload history, retries), `moderation`, `compliance`, `provenance`,
`render_verification_service`, `ffmpeg_skill_adapter`, `analytics`, `workflow`, `notifications`.

## Three pipelines

- **faceless** (default, zero cost): local LLM script only when `AUTOMATION_LLM_SCRIPT=true`
  and the model is installed; otherwise a deterministic template that makes no factual claims.
  Scene cards via PIL, silent audio track (or Windows SAPI TTS when `AUTOMATION_TTS_ENABLED=true`),
  estimated SRT timing, real FFmpeg concat + subtitle burn. Recorded method is always returned.
- **text_to_video** and **image_to_video**: require a real configured provider. When none is
  available, or the provider returns `BLOCKED_*`, the cycle ends `BLOCKED` with the provider's
  reason. Remote/paid providers are also blocked when the policy spending limit is `0`.

## QA gate and automatic publishing

`qa_gate.evaluate` runs technical verification on the real rendered file, moderation on title and
narration, and rights documentation checks, and returns:

- `PASS` → eligible for automatic publishing;
- `FAIL` → cycle `QUARANTINED`;
- `UNCERTAIN` → cycle `QUARANTINED` for manual review.

On `PASS`, if `policy.auto_publish_enabled` is true and publishing is not paused, each configured
platform goes through the existing release chain (compliance assessment, passport, file hash,
platform policy verification, render QA report, account eligibility, AI disclosure), then
`release.approve(actor="automation-policy")`, campaign creation, approval, submission and
`run_job`. No routine Boss approval is required.

Missing account, missing credentials, platform errors or blocked clearance produce a `BLOCKED`
result with the reason in the cycle and the Boss report. An upload is only marked `PUBLISHED`
when the platform adapter returns a confirmed `publication_id` and URL.

### Platform requirements (verified against current official APIs)

- **YouTube Data API v3**: OAuth 2.0 token with upload scope, resumable upload session
  (`uploadType=resumable`), snippet + status parts, optional `thumbnails.set`. Visibility defaults
  to `private` unless metadata explicitly overrides it. Expired tokens refresh using
  `YOUTUBE_CLIENT_ID` / `YOUTUBE_CLIENT_SECRET`. Quota limits apply per project.
- **Instagram Graph API**: `POST /{ig-user-id}/media` with `media_type=REELS` and a publicly
  reachable `video_url`, poll `status_code` until `FINISHED`, then `POST /{ig-user-id}/media_publish`.
  Instagram does not accept local binary uploads or arbitrary thumbnails for Reels. Set
  `INSTAGRAM_CLIENT_ID` and either `INSTAGRAM_PUBLIC_BASE_URL` or `metadata.video_url`.

Both adapters fail closed with `NOT_CONFIGURED` when credential environment variables or the
connected account token are missing.

## Boss controls

`AutomationPolicy` stores allowed/prohibited topics, platforms, schedule, formats, quality
thresholds, providers, spending limit, concurrency, cooldown and `auto_publish_enabled`.
The Boss can:

- `POST /automation/policies/{id}/pause` with `{"scope": "all"}` or `{"scope":"publishing"}`
- `POST /automation/policies/{id}/resume` with the same scopes
- `POST /automation/cycles/run` for a manual cycle
- `POST /automation/scheduler/tick` to run due schedules immediately
- `DELETE /automation/memory/{id}` to delete memory

Default policy: `auto_publish_enabled=false`, `spending_limit=0`, schedule disabled.

## Scheduler and durability

- `AutomationSchedule` holds `interval_minutes`, `enabled`, `next_run_at`, `last_run_at`.
- `tick_scheduler` skips when a cycle is running, advances `next_run_at` after each run (no
  duplicate cycles), then calls the existing publishing scheduler and retry logic.
- `recover_interrupted_cycles` runs at startup and marks leftover `RUNNING` cycles as
  `INTERRUPTED` with the running stage marked failed.
- The background loop starts only when `AUTOMATION_SCHEDULER_ENABLED=true`; interval is
  `AUTOMATION_TICK_SECONDS` (default 60, minimum 15). It stops on shutdown.

## Memory

Workspace-scoped records with type, key, content/JSON, provenance, source id, confidence,
checksum dedup, expiry and soft delete. Secret-like keys or content (`secret`, `token`,
`password`, `api_key`, `credential`, `private key`, etc.) are rejected with HTTP 400.

## Analytics

Cycles call the existing `analytics.collect`. Only stored `AnalyticsMetricObservation` rows are
summarised; no metrics are invented. The existing analytics service creates `NOT_CONFIGURED`
collection jobs for platforms without authorized analytics adapters, which is reported honestly.

## Tests

`backend/tests/test_autonomous.py` runs the real pipeline (real media render, QA, release,
publishing, database persistence) for: faceless cycle with publish `BLOCKED` (no connected
account), prohibited/flagged content quarantined, pause/resume, text-to-video and image-to-video
`BLOCKED`, scheduler tick dedup and restart recovery, memory secret rejection/dedup/delete.

## Known limits in this environment

- No YouTube/Instagram OAuth credentials or connected accounts exist on this machine, so a real
  upload could not be confirmed; the pipeline reports `BLOCKED` with the reason.
- Text-to-video / image-to-video providers are not configured (and local hardware is limited), so
  those pipelines report `BLOCKED`.
- faster-whisper is not installed: subtitles use estimated even-split timing, marked as estimated.
- TTS uses a local silent track by default; Windows SAPI TTS is opt-in.
- New tables are created by startup `Base.metadata.create_all`; no Alembic revision was added
  (Alembic is not installed in this environment, consistent with earlier phases).
