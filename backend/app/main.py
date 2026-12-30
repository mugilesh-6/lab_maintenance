import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.config import settings
from app.database.session import engine
from app.middleware.errors import register_exception_handlers
from app.routers import (
    analytics,
    announcements,
    assignments,
    auth,
    complaints,
    computers,
    feedback,
    laboratories,
    maintenance,
    notifications,
    qr,
    reports,
    reservations,
    users,
)
from app.services.ws_manager import ws_manager

logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("labpulse.main")


@asynccontextmanager
async def lifespan(_: FastAPI):
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    logger.info("LabPulse API initialized. Upload directory: %s", settings.UPLOAD_DIR)
    yield
    logger.info("LabPulse API shutting down.")


app = FastAPI(
    title="LabPulse API — Smart Computer Lab Management & Fault Monitoring",
    description=(
        "Enterprise campus computer lab platform featuring QR-based fault reporting, "
        "concurrency-safe seat reservations (PostgreSQL 16 + btree_gist), live WebSocket updates, "
        "technician workflows, maintenance logbooks, and transparent operational analytics."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

# API v1 Routers
API_PREFIX = "/api/v1"
for r in (
    auth.router,
    users.router,
    laboratories.router,
    computers.router,
    qr.router,
    complaints.router,
    assignments.router,
    maintenance.router,
    reservations.router,
    notifications.router,
    announcements.router,
    feedback.router,
    analytics.router,
    reports.router,
):
    app.include_router(r, prefix=API_PREFIX)


@app.get(f"{API_PREFIX}/health", tags=["System"])
def health_check():
    db_ok = False
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            db_ok = True
    except Exception as exc:
        logger.warning("Health check DB failure: %s", exc)
    return JSONResponse(
        status_code=200 if db_ok else 503,
        content={
            "status": "ok" if db_ok else "degraded",
            "service": settings.APP_NAME,
            "database": "connected" if db_ok else "unreachable",
        },
    )


@app.websocket("/ws/live")
async def websocket_live(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        await websocket.send_json({"event": "connected", "data": {"message": "Live LabPulse stream active"}})
        while True:
            # Keep connection alive and tolerate lightweight client pings
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text('{"event":"pong"}')
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception:
        await ws_manager.disconnect(websocket)


# Serve uploaded images safely
uploads_path = Path(settings.UPLOAD_DIR)
uploads_path.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(uploads_path)), name="uploads")

# Serve built React SPA when present (Docker production mode)
frontend_dist = Path(settings.FRONTEND_DIST_DIR)
if frontend_dist.exists() and (frontend_dist / "index.html").exists():
    assets_dir = frontend_dist / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith(("api/", "ws/", "uploads/", "docs", "redoc", "openapi.json")):
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        candidate = frontend_dist / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(frontend_dist / "index.html"))
