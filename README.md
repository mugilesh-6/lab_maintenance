# LabPulse — Organized Full-Stack Project

This ZIP consolidates the original four feature folders into one project structure. Existing React pages, FastAPI routers, models, API routes, database migration, seed logic, WebSocket flow, and tests are retained; files have been reorganized, not feature-redesigned.

## Project structure

```text
LabPulse/
├── frontend/                 # React + TypeScript + Vite UI
├── backend/                  # FastAPI app, SQLAlchemy and Alembic migrations
├── database/                 # PostgreSQL setup notes
├── testing/
│   └── backend/              # Pytest API/unit/integration suite
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

## Requirements

Windows 10/11, Python 3.11+, Node.js 20+ and npm. Docker Desktop is recommended and supplies PostgreSQL 16.

## Recommended: run everything with Docker

Open PowerShell in the extracted `LabPulse` project folder:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and change `JWT_SECRET_KEY`, `POSTGRES_PASSWORD`, and the initial admin password before any non-demo use. Then run:

```powershell
docker compose up --build -d
docker compose ps
docker compose logs -f app
```

Open:
- Web app: http://localhost:3000
- Swagger API docs: http://localhost:3000/docs
- API health: http://localhost:3000/api/v1/health

Stop containers without deleting stored data:

```powershell
docker compose down
```

`docker compose down -v` also deletes the database and upload volumes.

## Run locally without Docker (PostgreSQL still required)

### 1. Start PostgreSQL 16

From the project root:

```powershell
docker compose up -d db
```

### 2. Configure environment

Copy `.env.example` to `.env`. For local execution, set:

```dotenv
POSTGRES_HOST=localhost
DATABASE_URL=postgresql+psycopg://labpulse_user:change_me_strong_db_password@localhost:5432/labpulse_db
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000
```

Keep the URL password and `POSTGRES_PASSWORD` identical.

### 3. Start backend (PowerShell terminal 1)

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
python -m app.database.init_db
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

If PowerShell blocks activation, use Command Prompt:

```cmd
.venv\Scripts\activate.bat
```

Backend URLs: http://127.0.0.1:8000/docs and http://127.0.0.1:8000/api/v1/health.

### 4. Start frontend (PowerShell terminal 2)

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL printed in the terminal (normally http://localhost:5173). Vite proxies `/api`, `/ws`, and `/uploads` to the backend.

## Demo login accounts

When `SEED_DEMO_DATA=true`, sample evaluation accounts are created:

| Role | Email | Password |
|---|---|---|
| Administrator | admin@labpulse.edu | ChangeMe@Admin123 |
| Lab Assistant | assistant@labpulse.edu | LabUser@123 |
| Technician | tech1@labpulse.edu | LabUser@123 |
| Technician | tech2@labpulse.edu | LabUser@123 |
| Student | student@labpulse.edu | LabUser@123 |
| Student | sophia@labpulse.edu | LabUser@123 |

Change defaults outside a local demo. Public administrator registration is intentionally disabled.

## Testing

Backend unit tests (from project root):

```powershell
pip install -r backend/requirements.txt
pytest testing/backend -v
```

PostgreSQL integration tests are automatically skipped when PostgreSQL is unavailable. To run them, set `DATABASE_URL` or `TEST_DATABASE_URL` to a reachable **dedicated test database** before running pytest. Do not point integration tests at important data.

Frontend tests:

```powershell
cd frontend
npm install
npm test
```

Frontend production build/type check:

```powershell
npm run build
```

## Notes

- PostgreSQL 16 is the supported database.
- Alembic migrations remain under `backend/alembic` so the existing migration configuration works unchanged. `database/` documents the database setup.
- The existing frontend Vitest test and setup remain under `frontend/src/test/`, where the frontend tooling expects them.
- Do not `cd` into `.venv\Scripts\activate.bat`; activation is a command. First enter `backend`, then execute the activation command.
