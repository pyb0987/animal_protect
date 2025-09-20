#!/usr/bin/env bash
set -euo pipefail

echo "[entrypoint] running alembic migrations..."
alembic upgrade head

echo "[entrypoint] starting consumer in background..."
python -u -m app.messaging.consumer &

echo "[entrypoint] starting app: $*"
exec "$@"
