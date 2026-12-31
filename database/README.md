# Database

LabPulse uses PostgreSQL 16. Start it from the project root:

```powershell
docker compose up -d db
```

SQLAlchemy session and database initialization are in `backend/app/database/`. Alembic migration definitions are in `backend/alembic/` and should remain there to preserve the existing migration setup. Connection settings are read from the root `.env` file.
