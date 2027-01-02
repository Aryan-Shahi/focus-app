from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

import app.tenancy  # noqa: F401  (registers the per-user data filtering)
from app.auth import require_user
from app import database
from app.database import create_db_and_tables, engine
from app.routers import actions, ai, auth, backup, calendar, habits, inbox, nodes, recurrences, settings, stats, time_report, timers, tree


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()  # runs once when the server starts
    yield


app = FastAPI(title="Focus / Study Productivity App", lifespan=lifespan)

app.add_middleware(GZipMiddleware, minimum_size=1000)  # compress larger responses


@app.middleware("http")
async def revalidate_pages(request, call_next):
    """Makes the browser check for a newer page/script instead of silently reusing an old copy."""
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


app.include_router(auth.router)  # register, login, logout (public)
for module in (nodes, timers, tree, habits, ai, stats, settings, actions, backup, time_report, inbox, calendar, recurrences):  # everything else needs a login
    app.include_router(module.router, dependencies=[Depends(require_user)])


@app.get("/api/health")
def health():
    """Basic check that the server is running."""
    return {"status": "ok"}


@app.get("/api/health/db")
def health_db():
    """Checks that the database connection works."""
    if engine is None:
        return {"database": "not configured", "detail": "Set DATABASE_URL in .env"}
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        if database.setup_failed:
            return {"database": "error", "detail": "Table setup failed at startup. See the server log."}
        return {"database": "connected"}
    except Exception as exc:
        # This route is public: keep connection details in the server log only.
        print(f"Database health check failed: {exc}")
        return {"database": "error", "detail": "Could not connect. See the server log."}


# Serve the frontend. Keep this LAST so it doesn't shadow the /api routes.
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
