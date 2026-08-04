#!/bin/sh
set -e

echo "Waiting for database..."
python <<'PY'
import sys
import time

import psycopg

from app.core.config import get_settings

url = get_settings().database_url.replace("postgresql+psycopg://", "postgresql://")

for attempt in range(30):
    try:
        with psycopg.connect(url, connect_timeout=3):
            break
    except psycopg.OperationalError:
        time.sleep(1)
else:
    print("Database not reachable after 30 attempts", file=sys.stderr)
    sys.exit(1)
PY

echo "Running migrations..."
alembic upgrade head

echo "Starting server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
