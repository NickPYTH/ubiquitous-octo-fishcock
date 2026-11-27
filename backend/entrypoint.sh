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

from urllib.parse import urlparse

endpoint = os.environ.get("MINIO_ENDPOINT", "http://minio:9000")
parsed = urlparse(endpoint)
host = parsed.hostname or "minio"
port = parsed.port or (443 if parsed.scheme == "https" else 9000)
for _ in range(60):
    try:
        with socket.create_connection((host, port), 2):
            break
    except OSError:
        time.sleep(1)
else:
    raise SystemExit(f"minio {host}:{port} is unavailable")
print("minio is ready", flush=True)
PY

python manage.py ensure_media_bucket

if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then
  python manage.py migrate --noinput
  python manage.py collectstatic --noinput
  python manage.py ensure_superuser
fi

exec "$@"
