from sqlalchemy import event

from app.database import engine
from tests.conftest import node


def test_period_uses_local_day_and_recent_is_newest_first(alice, bob):
    t = node(alice, "T", "task")
    for day, start, minutes in (("2026-03-09", "23:59", 1), ("2026-03-10", "00:00", 2), ("2026-03-10", "23:59", 3), ("2026-03-11", "00:00", 4)):
        body = {"node_id": t["id"], "day": day, "start": start, "minutes": minutes, "tz_offset": 345}
        assert alice.post("/api/stats/sessions", json=body).status_code == 201
    query = "/api/stats/breakdown?period=day&end=2026-03-10&tz_offset=345"
    assert alice.get(query).json()["total_seconds"] == 300
    assert bob.get(query).json()["total_seconds"] == 0
    recent = alice.get("/api/stats/recent?limit=2").json()
    assert [r["duration_seconds"] for r in recent] == [240, 180]
    assert alice.get(f"/api/stats/node/{t['id']}?end=2026-03-11").json()["total_seconds"] == 600


def test_copy_reads_the_tree_once(alice):
    root = node(alice, "R")
    for i in range(5):
        folder = node(alice, f"F{i}", parent_id=root["id"])
        node(alice, "task", "task", folder["id"])
    selects = []

    def count(conn, cursor, statement, *args):
        if statement.startswith("SELECT"):
            selects.append(statement)

    event.listen(engine, "before_cursor_execute", count)
    try:
        copy = alice.post(f"/api/nodes/{root['id']}/copy", json={"parent_id": None})
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert copy.status_code == 201
    print("SELECTS", len(selects))
    assert len(selects) < 8
    tree = alice.get("/api/tree").json()
    assert [c["title"] for c in tree[1]["children"]] == [f"F{i}" for i in range(5)]
