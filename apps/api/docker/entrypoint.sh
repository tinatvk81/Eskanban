#!/bin/sh
set -eu

# Apply schema changes before accepting traffic. This is safe for the current
# single-API-container Compose deployment; multi-replica rollout needs a
# dedicated one-off migration job before replicas are started.
alembic upgrade head

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
