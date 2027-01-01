import sqlite3

from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.config import settings
from app.database import create_db_and_tables, engine
from app.main import app
from tests.conftest import node


def test_everything_needs_login():
    c = TestClient(app)
    for path in ["/api/nodes", "/api/tree", "/api/habits", "/api/stats/summary", "/api/timers/current", "/api/ai/models"]:
        assert c.get(path).status_code == 401, path
    assert c.post("/api/ai/todos/preview", json={"text": "abc"}).status_code == 401
    assert c.get("/api/health").status_code == 200


def test_register_login_logout(alice):
    c = TestClient(app)
    assert c.post("/api/auth/register", json={"email": "ALICE@example.com", "password": "passw0rd!"}).status_code == 409
    assert c.post("/api/auth/register", json={"email": "bad", "password": "passw0rd!"}).status_code == 422
    assert c.post("/api/auth/register", json={"email": "c@example.com", "password": "short"}).status_code == 422
    assert c.post("/api/auth/login", json={"email": "alice@example.com", "password": "wrongpass1"}).status_code == 401
    assert c.post("/api/auth/login", json={"email": "alice@example.com", "password": "passw0rd!"}).status_code == 200
    assert c.get("/api/auth/me").json() == {"email": "alice@example.com"}
    c.post("/api/auth/logout")
    assert c.get("/api/nodes").status_code == 401
    assert TestClient(app, cookies={"session": "1.9999999999.forged"}).get("/api/nodes").status_code == 401


def test_lockout_and_closed_registration(alice, monkeypatch):
    c = TestClient(app)
    codes = [c.post("/api/auth/login", json={"email": "alice@example.com", "password": "wrongpass1"}).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]
    monkeypatch.setattr(settings, "allow_registration", False)
    assert c.post("/api/auth/register", json={"email": "n@example.com", "password": "passw0rd!"}).status_code == 403


def test_users_cannot_see_each_other(alice, bob):
    fa = node(alice, "A-folder"); ta = node(alice, "A-task", "task", fa["id"])
    h = alice.post("/api/habits", json={"name": "A-habit"}).json()
    alice.put(f"/api/habits/{h['id']}/logs/2026-12-23", json={"done": True})
    alice.post("/api/timers/start", json={"node_id": ta["id"]}); alice.post("/api/timers/stop")
    sid = alice.get("/api/stats/recent").json()[0]["id"]

    assert bob.get("/api/nodes").json() == [] and bob.get("/api/tree").json() == [] and bob.get("/api/habits").json() == []
    for r in [bob.get(f"/api/nodes/{fa['id']}"), bob.patch(f"/api/nodes/{fa['id']}", json={"title": "x"}),
              bob.delete(f"/api/nodes/{fa['id']}"), bob.post(f"/api/nodes/{fa['id']}/move", json={"parent_id": None}),
              bob.post(f"/api/nodes/{fa['id']}/copy", json={"parent_id": None}),
              bob.post("/api/nodes", json={"title": "x", "node_type": "task", "parent_id": fa["id"]}),
              bob.post("/api/timers/start", json={"node_id": ta["id"]}), bob.get(f"/api/stats/node/{fa['id']}"),
              bob.delete(f"/api/stats/sessions/{sid}"), bob.delete(f"/api/habits/{h['id']}"),
              bob.put(f"/api/habits/{h['id']}/logs/2026-12-23", json={"done": False}),
              bob.post("/api/ai/syllabus/confirm", json={"plan": {"subject": "S", "units": [{"title": "u"}]}, "parent_id": fa["id"]})]:
        assert r.status_code == 404
    assert bob.get("/api/stats/summary").json()["totals"]["sessions"] == 0
    assert bob.get("/api/habits/overview", params={"end": "2026-12-23"}).json()["logs"] == []
    assert len(alice.get("/api/nodes").json()) == 1 and len(alice.get("/api/stats/recent").json()) == 1


def test_upgrade_of_old_database_and_first_user_adopts_data():
    from sqlmodel import SQLModel
    SQLModel.metadata.drop_all(engine)
    path = settings.database_url.replace("sqlite:///", "")
    con = sqlite3.connect(path)
    con.executescript("""
    DROP TABLE IF EXISTS habit_logs; DROP TABLE IF EXISTS users;
    CREATE TABLE nodes (id integer primary key, parent_id integer, node_type varchar, title varchar, is_done boolean, position integer, total_seconds integer, created_at datetime);
    CREATE TABLE habits (id integer primary key, name varchar, created_at datetime);
    CREATE TABLE timer_sessions (id integer primary key, node_id integer, mode varchar, started_at datetime, ended_at datetime, duration_seconds integer);
    CREATE UNIQUE INDEX one_running_timer ON timer_sessions ((1)) WHERE ended_at IS NULL;
    INSERT INTO nodes VALUES (1,NULL,'folder','Old folder',0,0,0,'2026-01-01');
    INSERT INTO habits VALUES (1,'Old habit','2026-01-01');
    """)
    con.commit(); con.close()
    create_db_and_tables(); create_db_and_tables()  # running twice is safe
    insp = inspect(engine)
    assert all("user_id" in [c["name"] for c in insp.get_columns(t)] for t in ["nodes", "habits", "timer_sessions"])
    assert "one_running_timer" not in [i["name"] for i in insp.get_indexes("timer_sessions")]
    first, second = TestClient(app), TestClient(app)
    assert first.post("/api/auth/register", json={"email": "a@example.com", "password": "passw0rd!"}).json()["adopted_existing_data"] is True
    second.post("/api/auth/register", json={"email": "b@example.com", "password": "passw0rd!"})
    assert [n["title"] for n in first.get("/api/nodes").json()] == ["Old folder"]
    assert [h["name"] for h in first.get("/api/habits").json()] == ["Old habit"]
    assert second.get("/api/nodes").json() == []
