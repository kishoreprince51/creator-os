# Creator OS — Agent Notes (verified lessons)

## Backend (FastAPI + SQLAlchemy, `backend/`)
- Run tests from `backend/`: `python -m pytest tests/test_video_engine.py -q`. Long renders/tests need a background run with a log file; pytest buffers output without `-s`.
- Startup runs `Base.metadata.create_all`, then Alembic migrations (which fail harmlessly here: `alembic` is not installed — pre-existing warning), then interrupted-workflow/automation/video-job recovery. Keep recovery fast and network-free.
- SQLAlchemy `db.refresh(obj)` discards uncommitted pending attribute changes on `obj`. In `video_jobs.execute_job`, never call `refresh()` between mutating `output_path`/`qa_report` and committing success — it silently wiped the output reference. Commit or flush first.
- Columns typed `String` receive Python values as-is; assign `str(approval.id)` (not a `UUID` object) or SQLite fails with `type 'UUID' is not supported`.
- `psutil` is not installed in this environment. `hardware.detect_memory()` falls back to Windows ctypes `GlobalMemoryStatusEx`, then `/proc/meminfo`.
- Do not enable `AUTOMATION_LLM_SCRIPT` or `AUTOMATION_TTS_ENABLED` by default in request paths: both can block for 40s+ on this machine. The faceless engine is deterministic and free by default.
- Cloud video providers (Replicate, fal) must never run without: known price (`*_PRICE_PER_SECOND_USD`), estimate within `VIDEO_SPENDING_LIMIT_USD` (default 0), and explicit `approved_cost=true`. The API returns HTTP 402 otherwise and creates no job.
- Media validation: `media_validation` only compares top-level MIME (image/* accepts PNG bytes named .webp). The video-engine upload route adds a strict PIL format-vs-extension check.

## Frontend (Next.js, `frontend/`)
- `npx tsc --noEmit` and `npm run build` are the checks. New Video Studio lives at `/video-studio`; the older `/video-production` page is preserved.
- Next.js dev locks one dev server per project directory (`.next/dev/lock`); a second `next dev` exits with "Another next dev server is already running". Stop the old PID first, or use the port it reports.
- API base is inlined from `NEXT_PUBLIC_API_URL` at dev/build start (default `http://localhost:8000/api/v1`). If port 8000 is occupied by an older backend, run the new backend on another port (e.g. 8010), set `CORS_ORIGINS` to include the frontend origin, and start the frontend with `NEXT_PUBLIC_API_URL` pointing at it.
- Auth token key in localStorage is `creatoros_access_token`; media URLs need `?token=` because `<video src>` cannot send an Authorization header.
- `preview_page` locators can target labels: `label:has-text("Duration (seconds)") input`.
