#!/usr/bin/env bash
set -euo pipefail

: "${DATABASE_URL:?DATABASE_URL is required}"

TS=$(date -u +"%Y%m%dT%H%M%SZ")
OUT_DIR="${BACKUP_DIR:-./backups}"
mkdir -p "$OUT_DIR"
OUT="$OUT_DIR/creatoros_db_$TS.sql.gz"

# Extract connection params (assumes postgresql URL)
echo "Backing up database to $OUT"
pg_dump "$DATABASE_URL" | gzip > "$OUT"
echo "Backup complete: $OUT"
ls -lh "$OUT"
