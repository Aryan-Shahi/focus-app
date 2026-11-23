from sqlmodel import Session, create_engine

from app.config import settings

# The engine is only created if DATABASE_URL is set, so the app can still
# start (and show a clear message) before the database is configured.
engine = (
    create_engine(settings.database_url, pool_pre_ping=True)
    if settings.database_url
    else None
)


def get_session():
    """FastAPI dependency: yields a database session."""
    if engine is None:
        raise RuntimeError("DATABASE_URL is not set. Check your .env file.")
    with Session(engine) as session:
        yield session
