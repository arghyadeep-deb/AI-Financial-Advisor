#!/bin/sh
# Start command on Render: migrate, run the operations worker, then serve.
# One container does both because a Render disk attaches to one service only.
set -eu

mkdir -p "$PRIVATE_STORAGE_ROOT" "$(dirname "$SUPPRESSION_JOURNAL")"
python -m backend.core.migrations_runner upgrade

# Retention, export expiry, resumed deletions and in-app notices. A failed pass is retried.
(
  while true; do
    python -m backend.workers.operations || echo "operations pass failed" >&2
    python -m backend.workers.notifications || echo "notifications pass failed" >&2
    sleep 60
  done
) &

exec python -m uvicorn backend.main:app --host 0.0.0.0 --port "${PORT:-8000}" --no-proxy-headers
