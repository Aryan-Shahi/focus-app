from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.database import create_db_and_tables, engine
from app.routers import ai, habits, nodes, timers, tree


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()  # runs once when the server starts
    yield


app = FastAPI(title="Focus / Study Productivity App", lifespan=lifespan)

app.include_router(nodes.router)
app.include_router(timers.router)
app.include_router(tree.router)
app.include_router(habits.router)
app.include_router(ai.router)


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
        return {"database": "connected"}
    except Exception as exc:
        return {"database": "error", "detail": str(exc)}


# Serve the frontend. Keep this LAST so it doesn't shadow the /api routes.
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
