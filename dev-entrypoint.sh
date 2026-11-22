#!/bin/sh
# Dev entrypoint: wait for Postgres, apply migrations, then run the autoreloading server.
set -e

wait_for_db() {
    uv run python - <<'PY'
import os
import sys

import psycopg

try:
    psycopg.connect(
        host=os.environ.get("POSTGRES_HOST", "db"),
        port=os.environ.get("POSTGRES_PORT", "5432"),
        dbname=os.environ.get("POSTGRES_DB", "partslib"),
        user=os.environ.get("POSTGRES_USER", "partslib"),
        password=os.environ.get("POSTGRES_PASSWORD", "partslib"),
    ).close()
except Exception as exc:  # noqa: BLE001 - dev script, any failure means "not ready"
    print(f"postgres not ready: {exc}", file=sys.stderr)
    sys.exit(1)
PY
}

until wait_for_db; do
    echo "waiting for postgres..."
    sleep 1
done

uv run manage.py migrate --noinput
exec uv run manage.py runserver 0.0.0.0:8000
