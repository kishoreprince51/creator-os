# Integration Gap Analysis

Date: 2026-12-16

## 1. Existing capabilities

- FastAPI backend with 29 routers.
- Next.js frontend with 29 app pages.
- SQLAlchemy models and Alembic migrations.
- Task state machine with progress and heartbeat.
- Celery app and task executor registry.
- Local storage plus S3-compatible storage abstraction.
- Research connectors for GitHub, Hugging Face, arXiv, Stack Exchange, Reddit, X, Discord.
- Media pipeline for metadata, audio extraction, transcription, frames, scenes, analysis.
- Publishing workflow with OAuth scaffolding and fail-closed adapters.
- Compliance, moderation, safety, provenance, release, analytics services.
- Boss dashboard, workflows, tasks, notifications, settings, accounts, calendar.

## 2. Missing or partial capabilities

| Capability | Existing | Missing | Priority |
|---|---|---|---|
| Universal provider registry | Basic integration rows | Standard adapter interface, health, quota, audit | High |
| Agent observability | Audit logs and task history | Trace spans, model, token, latency, tool calls | High |
| Durable workflows | Celery and task state | Persistent recovery, dead-letter handling | Medium |
| Licensed media discovery | None | Openverse and Wikimedia Commons adapters | High |
| Advanced transcription | Whisper CPU/GPU | Word alignment, diarization | Medium |
| Scene detection | FFmpeg scene detection | PySceneDetect adapter and quality report | Medium |
| Cloud media storage | S3 abstraction | R2-specific tests and lifecycle handling | Medium |
| Real publishing | OAuth scaffolding | Authorized adapters and quota tracking | Blocked external |
| Trend intelligence | Research connectors | RSS, GDELT, scheduled collection | Medium |
| Rights registry | Compliance models | Asset-level rights records and license checks | High |
| Boss dashboard expansion | Core pages | Integration health, observability, quality reports | Medium |
| Cost governance | Budget models | Provider quota and spending alerts | Medium |

## 3. Proposed providers

| Need | Proposed provider | Source | License | Notes |
|---|---|---|---|---|
| Agent tracing | Langfuse | https://github.com/langfuse/langfuse | MIT core, enterprise extras | Optional, local or cloud |
| OpenTelemetry | OpenTelemetry | https://opentelemetry.io/ | Apache 2.0 | Vendor-neutral traces |
| Durable workflows | Temporal | https://github.com/temporalio/temporal | MIT | Evaluate only; likely too heavy |
| Licensed images/audio | Openverse API | https://api.openverse.org/v1/ | API terms apply | License metadata included |
| Licensed media | Wikimedia Commons API | https://commons.wikimedia.org/wiki/Commons:API | Varies by file | Attribution required |
| Word-level transcription | whisperX | https://github.com/m-bain/whisperX | BSD-2-Clause | Extra dependencies |
| Scene detection | PySceneDetect | https://github.com/Breakthrough/PySceneDetect | BSD-3-Clause | OpenCV dependency |
| Cloud storage | Cloudflare R2 | https://developers.cloudflare.com/r2/ | Service terms | S3 compatible |
| AI evaluation | promptfoo | https://github.com/promptfoo/promptfoo | MIT | Local evaluation |
| AI evaluation | DeepEval | https://github.com/confident-ai/deepeval | Apache 2.0 | Optional |

## 4. Implementation decisions

- Keep the existing Celery and task system. Do not add Temporal unless durable recovery becomes a measured requirement.
- Add Langfuse and OpenTelemetry as optional integrations. Creator OS must run without them.
- Add Openverse and Wikimedia Commons as license-aware discovery adapters.
- Add PySceneDetect and whisperX as optional media adapters.
- Extend the existing S3 storage adapter for R2 rather than adding provider-specific business logic.
- Keep publishing adapters fail-closed until authorized credentials exist.
- Do not add AGPL or restricted-license dependencies.
- Do not fake successful external connections.
- Do not publish test content publicly.
