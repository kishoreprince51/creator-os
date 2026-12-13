# PHASE 16 — DEPLOYMENT GUIDE

## 1. Local development

```bash
# infra
docker compose up -d postgres redis
# backend
cd backend
cp .env.example .env
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
# frontend
cd frontend
npm install
npm run dev
```

## 2. Staging (Docker Compose)

```bash
cp backend/.env.example backend/.env
# edit backend/.env
docker compose up -d --build
```

Services: postgres, redis, backend, frontend. Health checks configured.

## 3. Production (recommended, not executed)

- Use managed PostgreSQL and Redis.
- Use S3-compatible object storage.
- Run backend container behind reverse proxy (TLS).
- Run frontend on Vercel or container.
- Run a separate worker process (NOT yet implemented) for media/render jobs.
- Configure OAuth callback URLs per environment.
- Set APP_ENV=production, DEBUG=false, strong SECRET_KEY.

## 4. Rollback

- Keep previous container image tag.
- Restore database from backup (`scripts/restore_db.sh`) if migration failed.
- Revert to previous image.

## 5. Smoke tests

- GET /health -> 200.
- POST /api/v1/auth/login with boss credentials.
- GET /api/v1/dashboard/overview.
- Frontend loads /login.

## 6. Manual setup required

See PHASE_16_RELEASE_CHECKLIST.md.
