# Integration Setup Guide

Date: 2026-12-16

## 1. Local development

1. Copy `backend/.env.example` to `backend/.env`.
2. Start PostgreSQL and Redis if needed.
3. Run the backend.
4. Run the frontend.
5. Open the dashboard.

## 2. Optional integrations

### Langfuse

Set:
- `LANGFUSE_PUBLIC_KEY`
- `LANGFUSE_SECRET_KEY`
- `LANGFUSE_HOST`

If these are empty, Creator OS runs without Langfuse.

### OpenTelemetry

Set:
- `OTEL_ENABLED=true`

### Cloud storage

Set:
- `STORAGE_PROVIDER=s3` or `r2`
- `S3_ENDPOINT`
- `S3_BUCKET`
- `S3_ACCESS_KEY`
- `S3_SECRET_KEY`

### Licensed media discovery

No credentials are required for basic Openverse and Wikimedia Commons access. Rate limits still apply.

### Advanced media tools

Install optional packages separately:
- `whisperx`
- `scenedetect`

These are not required for normal operation.

## 3. Publishing

Set platform credentials only after app review:
- `YOUTUBE_CLIENT_ID`
- `YOUTUBE_CLIENT_SECRET`
- `INSTAGRAM_CLIENT_ID`
- `INSTAGRAM_CLIENT_SECRET`

Until then, publishing remains blocked or not configured.

## 4. Safety

- Do not commit `.env`.
- Do not expose secrets in frontend code.
- Do not publish test videos publicly.
- Do not enable paid services without approval.
