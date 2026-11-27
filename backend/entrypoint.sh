#!/bin/sh
set -eu

python <<'PY'
import os
import socket
import time

host = os.environ.get("POSTGRES_HOST", "db")
port = int(os.environ.get("POSTGRES_PORT", "5432"))
for _ in range(60):
    try:
        with socket.create_connection((host, port), 2):
            break
    except OSError:
        time.sleep(1)
else:
    raise SystemExit(f"postgres {host}:{port} is unavailable")
print("postgres is ready", flush=True)
PY

if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then
  python manage.py migrate --noinput
  python manage.py collectstatic --noinput
  python manage.py ensure_superuser
fi

exec "$@"
