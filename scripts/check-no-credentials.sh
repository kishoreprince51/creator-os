#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PATTERNS=("ChangeMe123" "boss@creatoros.local" "default password")
FAIL=0
for p in "${PATTERNS[@]}"; do
  if grep -R --exclude-dir=node_modules --exclude-dir=.git -n "$p" "$ROOT/frontend/src" "$ROOT/frontend/out" 2>/dev/null; then
    echo "FOUND forbidden pattern: $p"
    FAIL=1
  fi
done
if [ "$FAIL" -ne 0 ]; then
  echo "Credential scan FAILED"
  exit 1
fi
echo "Credential scan PASSED"
