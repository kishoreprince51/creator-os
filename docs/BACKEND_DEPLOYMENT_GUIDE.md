# Backend Deployment Guide (CreatorOS AI)

## Runtime
- Python, FastAPI, Uvicorn.
- Database: SQLite by default (`creatoros.db`).

## Start (development)
1. Create and activate a Python virtual environment.
2. Install dependencies from `backend/requirements.txt` (if present).
3. Run `uvicorn app.main:app --host 127.0.0.1 --port 8000` from `backend/`.

## Migrations
- Migrations run automatically on startup under a file lock (`var/migration.lock`).
- Alembic `upgrade head` is applied before seeding.

## Environment
- `DATABASE_URL`: database connection string.
- `CORS_ORIGINS`: allowed origins (comma-separated).
- `SECRET_KEY`: JWT signing secret (required in production).
- `IS_PRODUCTION`: enables secure cookies.

## Health checks
- `GET /health` returns `{"status":"ok"}`.
- `GET /ready` checks database and Redis.

## Notes
- Keep `SECRET_KEY` and database files out of client bundles.
- Do not commit credentials.
