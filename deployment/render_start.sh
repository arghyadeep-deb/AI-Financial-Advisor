#!/bin/sh
# Start command on Render (free web service): migrate, then serve.
# Retention, export expiry, deletions and notices run inside the web app (OPERATIONS_IN_PROCESS=true).
# The free plan has no disk: the paths below are temporary and are emptied whenever the service restarts.
set -eu

mkdir -p "$PRIVATE_STORAGE_ROOT" "$(dirname "$SUPPRESSION_JOURNAL")"
python -m backend.core.migrations_runner upgrade

exec python -m uvicorn backend.main:app --host 0.0.0.0 --port "${PORT:-8000}" --no-proxy-headers
