"""Small, numbered, additive database upgrades. Each runs once and never deletes data.

New tables are made by `create_all`; only changes to existing tables need an entry here.
Every upgrade also checks the real columns, so running it twice is harmless.
"""
from sqlalchemy import inspect, text

TASK_DETAIL_COLUMNS = {
    "priority": "INTEGER NOT NULL DEFAULT 0",
    "due_date": "DATE",
    "due_time": "VARCHAR(5)",
    "estimate_minutes": "INTEGER",
    "notes": "TEXT NOT NULL DEFAULT ''",
    "completed_at": "TIMESTAMP WITH TIME ZONE",
}


def task_details(conn):
    have = {c["name"] for c in inspect(conn).get_columns("nodes")}
    for name, kind in TASK_DETAIL_COLUMNS.items():
        if name not in have:
            conn.execute(text(f"ALTER TABLE nodes ADD COLUMN {name} {kind}"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_nodes_due_date ON nodes (due_date)"))
    protect(conn, "schema_migrations", "action_log")


def protect(conn, *tables):
    """Supabase publishes tables through its own API; row-level security closes that door.

    The app connects as the table owner, which is not restricted by it.
    """
    if conn.dialect.name == "postgresql":
        for table in tables:
            conn.execute(text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))


def inbox(conn):
    protect(conn, "inbox_items")  # the table itself is made by create_all


def calendar(conn):
    protect(conn, "schedule_blocks")


def recurring(conn):
    protect(conn, "recurrences", "recurrence_occurrences")


MIGRATIONS = [(41, "task planning details and action history", task_details),
              (44, "quick capture inbox", inbox),
              (45, "calendar time blocks", calendar),
              (47, "recurring tasks", recurring)]


def run(conn):
    applied = {row[0] for row in conn.execute(text("SELECT version FROM schema_migrations"))}
    for version, name, upgrade in MIGRATIONS:
        if version not in applied:
            upgrade(conn)
            conn.execute(
                text("INSERT INTO schema_migrations (version, name, applied_at) "
                     "VALUES (:v, :n, CURRENT_TIMESTAMP)"),
                {"v": version, "n": name},
            )
