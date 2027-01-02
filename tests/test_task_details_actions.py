import sqlite3

from sqlalchemy import inspect

from app.config import settings
from app.database import create_db_and_tables, engine
from tests.conftest import node


def act(client, name, code=200, **params):
    r = client.post(f"/api/actions/{name}", json=params)
    assert r.status_code == code, r.text
    return r.json()


def history(client):
    return client.get("/api/actions/history").json()


def test_details_deadline_and_validation(alice):
    t = act(alice, "create_task", title="  Compiler  ", due_date="2027-01-10", due_time="17:00",
            priority=3, estimate_minutes=120)
    assert (t["title"], t["priority"], t["due_date"], t["estimate_minutes"]) == ("Compiler", 3, "2027-01-10", 120)
    assert alice.get("/api/tree").json()[0]["due_time"] == "17:00"
    t = act(alice, "update_task", task_id=t["id"], due_date=None)
    assert t["due_date"] is None and t["due_time"] is None and t["priority"] == 3
    for bad in ({"priority": 9}, {"due_time": "25:00"}, {"due_time": "10:00"}, {"title": " "},
                {"priority": None}, {"user_id": 5}):
        act(alice, "update_task", 422, task_id=t["id"], **bad)
    folder = node(alice, "F")
    act(alice, "update_task", 400, task_id=folder["id"], priority=1)
    act(alice, "drop_tables", 404)


def test_completion_time_through_old_route_and_action(alice):
    t = node(alice, "T", "task")
    done = alice.patch(f"/api/nodes/{t['id']}", json={"is_done": True}).json()
    assert done["is_done"] and done["completed_at"]
    again = act(alice, "complete_task", task_id=t["id"])
    assert again["completed_at"] == done["completed_at"]  # repeating keeps the first time
    assert [h["action"] for h in history(alice)] == ["complete_task", "create_task"]
    open_again = act(alice, "complete_task", task_id=t["id"], done=False)
    assert open_again["completed_at"] is None


def test_undo(alice):
    t = node(alice, "T", "task")
    act(alice, "complete_task", task_id=t["id"])
    last = history(alice)[0]["id"]
    assert alice.post(f"/api/actions/history/{last}/undo").status_code == 200
    now = alice.get(f"/api/nodes/{t['id']}").json()
    assert not now["is_done"] and now["completed_at"] is None
    assert alice.post(f"/api/actions/history/{last}/undo").status_code == 409

    # undoing an un-tick restores the original completion time
    first = act(alice, "complete_task", task_id=t["id"])["completed_at"]
    act(alice, "complete_task", task_id=t["id"], done=False)
    alice.post(f"/api/actions/history/{history(alice)[0]['id']}/undo")
    assert alice.get(f"/api/nodes/{t['id']}").json()["completed_at"] == first

    # a later edit of the same field blocks the older undo
    act(alice, "update_task", task_id=t["id"], priority=1)
    older = history(alice)[0]["id"]
    act(alice, "update_task", task_id=t["id"], priority=2)
    assert alice.post(f"/api/actions/history/{older}/undo").status_code == 409


def test_undo_create_never_loses_recorded_time(alice):
    keep, drop = node(alice, "keep", "task"), node(alice, "drop", "task")
    alice.post("/api/timers/start", json={"node_id": keep["id"]})
    alice.post("/api/timers/stop")
    by_target = {h["target_id"]: h["id"] for h in history(alice)}
    assert alice.post(f"/api/actions/history/{by_target[keep['id']]}/undo").status_code == 409
    assert alice.post(f"/api/actions/history/{by_target[drop['id']]}/undo").status_code == 200
    assert [n["title"] for n in alice.get("/api/nodes").json()] == ["keep"]


def test_actions_are_private(alice, bob):
    t = node(alice, "secret", "task")
    entry = history(alice)[0]["id"]
    assert history(bob) == []
    act(bob, "update_task", 404, task_id=t["id"], priority=1)
    act(bob, "complete_task", 404, task_id=t["id"])
    act(bob, "create_task", 404, title="x", parent_id=node(alice, "F")["id"])
    assert bob.post(f"/api/actions/history/{entry}/undo").status_code == 404


def test_upgrade_keeps_existing_tasks():
    from sqlmodel import SQLModel
    SQLModel.metadata.drop_all(engine)
    con = sqlite3.connect(settings.database_url.replace("sqlite:///", ""))
    con.executescript("""
    CREATE TABLE nodes (id integer primary key, user_id integer, parent_id integer, node_type varchar,
      title varchar, is_done boolean, position integer, total_seconds integer, created_at datetime);
    INSERT INTO nodes VALUES (1,NULL,NULL,'task','Old task',1,0,90,'2026-01-01');
    """)
    con.commit(); con.close()
    create_db_and_tables(); create_db_and_tables()
    columns = {c["name"] for c in inspect(engine).get_columns("nodes")}
    assert {"priority", "due_date", "due_time", "estimate_minutes", "notes", "completed_at"} <= columns
    con = sqlite3.connect(settings.database_url.replace("sqlite:///", ""))
    assert con.execute("SELECT title,is_done,total_seconds,priority,notes,completed_at FROM nodes").fetchall() == [
        ("Old task", 1, 90, 0, "", None)]
    assert con.execute("SELECT count(*) FROM schema_migrations").fetchone() == (1,)
    con.close()
