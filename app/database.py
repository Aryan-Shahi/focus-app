from sqlmodel import Session, SQLModel, create_engine

from app.config import settings

# The engine is only created if DATABASE_URL is set, so the app can still
# start (and show a clear message) before the database is configured.
engine = (
    create_engine(settings.database_url, pool_pre_ping=True)
    if settings.database_url
    else None
)


def create_db_and_tables():
    """Creates any missing tables. Existing tables are left untouched."""
    if engine is None:
        print("WARNING: DATABASE_URL not set - skipping table creation.")
        return
    from app import models  # noqa: F401  (importing registers the tables)

    try:
        SQLModel.metadata.create_all(engine)
    except Exception as exc:
        print(f"WARNING: could not create tables: {exc}")


def get_session():
    """FastAPI dependency: yields a database session."""
    if engine is None:
        raise RuntimeError("DATABASE_URL is not set. Check your .env file.")
    with Session(engine) as session:
        yield session
