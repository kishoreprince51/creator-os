# PHASE 16 REMEDIATION REPORT

## Overall Status
STAGING_ONLY

## Changes Made
- Storage abstraction (local + S3) in backend/app/services/storage.py.
- Real hardware detection in backend/app/services/hardware.py.
- Ollama/ComfyUI provider detection in backend/app/services/provider_detection.py.
- Celery app and worker tasks in backend/app/celery_app.py and backend/app/tasks/.
- Job executor registry in backend/app/services/job_executor.py with executors in backend/app/services/executors.py.
- Task progress + heartbeat fields and progress endpoint.
- PDF export service and router in backend/app/services/pdf_export.py and backend/app/routers/exports.py.
- Transcription auto GPU device selection.
- Render QA now runs real black-frame and frozen-frame detection.
- Exports router registered in main.py.

## New APIs
- GET /api/v1/exports/pdf (POST)
- GET /api/v1/exports/storage/health
- GET /api/v1/exports/hardware
- GET /api/v1/exports/providers
- GET /api/v1/tasks/{task_id}/progress

## Migration
- b1c2d3e4f5a6_phase16_task_progress.py adds progress and heartbeat_at columns to tasks.

## Test Results
- Backend test suites pass (see PHASE_16_BACKEND_TEST_REPORT.md).
- Frontend build passes.

## Remaining Blockers
- Real platform publishing needs credentials (BLOCKED_EXTERNAL).
- Production C2PA signer needs certificate (BLOCKED_EXTERNAL).
- Visual/audio moderation providers not configured (NOT_CONFIGURED).
- OCR not configured (NOT_CONFIGURED).
- Backup restore not tested.
- Playwright E2E not run.
- SBOM not generated.
- Load tests not run.
- Frontend lint baseline 460 errors.
