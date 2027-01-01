"""Saves every table to backup-<time>.json (read-only). Run: python -m scripts.backup"""
import json
from datetime import datetime

from sqlalchemy import inspect, select

from app import models  # noqa: F401
from app.database import SQLModel, engine

if engine is None:
    raise SystemExit("DATABASE_URL is not set.")
name = f"backup-{datetime.now():%Y%m%d-%H%M%S}.json"
existing = set(inspect(engine).get_table_names())
with engine.connect() as conn:
    data = {t.name: [dict(r) for r in conn.execute(select(t)).mappings()]
            for t in SQLModel.metadata.sorted_tables if t.name in existing}
with open(name, "w", encoding="utf-8") as f:
    json.dump(data, f, default=str)
print("Saved", name, {k: len(v) for k, v in data.items()})
