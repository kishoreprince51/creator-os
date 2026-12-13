# PHASE 16 — ENVIRONMENT CONFIGURATION

## 1. Environments

Development, testing, staging, production. Use separate DATABASE_URL, REDIS_URL, SECRET_KEY, CORS_ORIGINS, OAuth callbacks, storage buckets per environment.

## 2. .env.example

See `backend/.env.example`. Required in production:

- APP_ENV=production
- DEBUG=false
- DATABASE_URL (PostgreSQL)
- SECRET_KEY (>=32 chars, not default)
- CORS_ORIGINS (no wildcard)
- REDIS_URL

## 3. Validation

`app/config.py` validates production configuration at import time. Missing/weak values raise RuntimeError in production.

## 4. Secrets

Never commit `.env`. Store secrets in a secret manager in production. Rotate via runbook.

## 5. Frontend

`NEXT_PUBLIC_API_URL` points to backend API base including /api/v1.
