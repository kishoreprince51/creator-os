#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 <backup.sql.gz>"
  exit 1
fi

: "${DATABASE_URL:?DATABASE_URL is required}"

FILE="$1"
if [ ! -f "$FILE" ]; then
  echo "Backup file not found: $FILE"
  exit 1
fi

echo "WARNING: This will overwrite the database at $DATABASE_URL"
read -r -p "Type RESTORE to continue: " CONFIRM
if [ "$CONFIRM" != "RESTORE" ]; then
  echo "Aborted."
  exit 1
fi

echo "Restoring from $FILE"
gunzip -c "$FILE" | psql "$DATABASE_URL"
echo "Restore complete."
