# Test Execution Evidence

Date: 2026-12-16

## Backend

Command:
`cd backend && PYTHONPATH=. python -m pytest tests/test_media_discovery.py tests/test_integration_registry.py tests/test_observability.py tests/test_media_quality.py -q`

Result: 7 passed, 0 failed.

Command:
`cd backend && PYTHONPATH=. python -m pytest tests/test_creator.py tests/test_media.py tests/test_workflow.py -q`

Result: 13 passed, 0 failed.

Command:
`cd backend && PYTHONPATH=. python -c "from app.main import app; print(len(app.routes))"`

Result: 451 routes loaded.

## Frontend

Command:
`cd frontend && npx tsc --noEmit`

Result: exit 0.

Command:
`cd frontend && npm run build`

Result: exit 0, 36 routes.

Command:
`cd frontend && npx eslint src`

Result: 590 problems (575 errors, 15 warnings).

## Browser

- Crawl: 31 routes, desktop and mobile.
- Page errors: 0.
- Failed API responses: 0.
- Horizontal overflow: 0.
- Playwright visual suite: 37 passed, 1 skipped.

## Database

- SQLite database contains 219 tables.
- 17 Alembic migration files exist.
- Migrations run during application startup.

## Media pipeline

Debug test with a 3-second video:
- Upload: 200
- Process: 200
- Metadata, audio extraction, transcription, frame extraction, scene detection: COMPLETED
- Transcript export: 200
- Asset status: COMPLETED
