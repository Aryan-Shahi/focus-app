from sqlalchemy import inspect
from sqlmodel import Session, SQLModel, create_engine, text

from app.config import settings

# The engine is only created if DATABASE_URL is set, so the app can still
# start (and show a clear message) before the database is configured.
engine = (
    create_engine(settings.database_url, pool_pre_ping=True)
    if settings.database_url
    else None
)


def create_db_and_tables():
    """Creates missing tables and applies the small upgrades older databases need."""
    if engine is None:
        print("WARNING: DATABASE_URL not set - skipping table creation.")
        return
    from app import models  # noqa: F401  (importing registers the tables)

    try:
        SQLModel.metadata.create_all(engine)
        existing = inspect(engine)
        with engine.begin() as conn:
            # Step 12 upgrade: every table that holds user data gets an owner column.
            for table in ("nodes", "habits", "timer_sessions"):
                if "user_id" not in {c["name"] for c in existing.get_columns(table)}:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN user_id INTEGER REFERENCES users(id) ON DELETE CASCADE"))
                    conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_{table}_user_id ON {table} (user_id)"))
            # Each user may have ONE running timer (an empty ended_at). The database enforces it.
            conn.execute(text("DROP INDEX IF EXISTS one_running_timer"))
            conn.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS one_running_timer_per_user "
                    "ON timer_sessions (user_id) WHERE ended_at IS NULL"
                )
            )
    except Exception as exc:
        print(f"WARNING: could not set up the database: {exc}")


def get_session():
    """FastAPI dependency: yields a database session."""
    if engine is None:
        raise RuntimeError("DATABASE_URL is not set. Check your .env file.")
    with Session(engine) as session:
        yield session
