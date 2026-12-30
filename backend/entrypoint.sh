#!/bin/sh
set -e

echo "[LabPulse] Waiting for PostgreSQL..."
python - <<'EOF'
import os, sys, time
from sqlalchemy import create_engine, text

url = os.environ.get("DATABASE_URL")
if not url:
    print("[LabPulse] ERROR: DATABASE_URL is not set", file=sys.stderr)
    sys.exit(1)

for attempt in range(1, 31):
    try:
        engine = create_engine(url, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        engine.dispose()
        print(f"[LabPulse] PostgreSQL is ready (attempt {attempt})")
        break
    except Exception as exc:
        print(f"[LabPulse] Waiting for database ({attempt}/30): {exc}")
        time.sleep(2)
else:
    print("[LabPulse] ERROR: Could not connect to PostgreSQL after 30 attempts", file=sys.stderr)
    sys.exit(1)
EOF

echo "[LabPulse] Running Alembic migrations..."
alembic upgrade head

echo "[LabPulse] Initializing admin account and optional demo data..."
python -m app.database.init_db

echo "[LabPulse] Starting FastAPI server on 0.0.0.0:8000..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips="*"
