# PHASE 16 — BACKUP AND RESTORE

## 1. Scope

Backup: PostgreSQL database, media_storage volume, Content Passports, provenance/audit records.

## 2. Database backup

`scripts/backup_db.sh` produces gzipped SQL dump. Schedule via cron or CI.

## 3. Object storage

Local volume `media_storage` in compose. For production, use S3 versioning + lifecycle.

## 4. Restore procedure

`scripts/restore_db.sh <backup.sql.gz>` (requires RESTORE confirmation). Restore media volume from backup.

## 5. Test status

Restore test: NOT performed. BLOCKED until executed against staging.

## 6. RPO/RTO

- RPO: 24h (daily backups).
- RTO: 4h (manual restore).
These are targets, not verified.
