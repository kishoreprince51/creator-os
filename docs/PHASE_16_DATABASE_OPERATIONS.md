# PHASE 16 — DATABASE OPERATIONS

## 1. Migrations

17 Alembic migrations present (phase 1-15). Apply with:

```bash
cd backend
alembic upgrade head
```

Always back up before migrating in production.

## 2. Health check

`GET /ready` checks database (SELECT 1) and Redis.

## 3. Backup

`scripts/backup_db.sh` (PostgreSQL). Test restore with `scripts/restore_db.sh`.

## 4. Restore test status

NOT performed in this environment (no production-like DB). Marked BLOCKED until executed.

## 5. Connection pooling

SQLAlchemy engine with pool_pre_ping. Configure pool size via DATABASE_URL query params if needed.

## 6. Migration locking

Not implemented. Use Alembic's default; for production, run migrations from a single job/container.
