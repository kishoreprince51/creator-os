# Phase 3 Repository Audit

## Existing systems
- FastAPI backend with SQLAlchemy, Alembic migrations.
- Next.js frontend.
- Manager Agent with task decomposition.
- Researcher Agent and research system.
- Agent registry, task engine, approvals, notifications, audit, projects.
- Redis/Celery configured; local tests use sync inline execution.

## Reuse points
- Agent registry pattern for Media Ingestion Agent and Video Analysis Agent.
- Task engine for processing jobs.
- Project ownership and workspace isolation.
- Storage via local filesystem; derivatives separated.

## Gaps
- No media tables.
- No FFmpeg integration.
- No transcription service.
- No frame/scene extraction.
- No media UI.

## Critical issues
- FFmpeg was not installed initially; now installed 9.1.
- faster-whisper installed; tiny model tested.
- No GPU requirement; CPU mode only.

## Decision
- Use FFmpeg/FFprobe for metadata and extraction.
- Use faster-whisper for transcription.
- Use PyAV/ffmpeg for frames; scene detection via FFmpeg scene filter.
- Store media under backend/media_storage by workspace/project.
