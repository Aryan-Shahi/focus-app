import json

from sqlmodel import SQLModel

from app import backup
from tests.conftest import node

RAW = {"Content-Type": "application/octet-stream"}


def send(client, path, data, code=200):
    r = client.post(path, content=data if isinstance(data, (str, bytes)) else json.dumps(data), headers=RAW)
    assert r.status_code == code, r.text
    return r.json()


def fill(client):
    folder = node(client, "=Study")
    task = client.post("/api/actions/create_task", json={
        "title": "Compiler", "parent_id": folder["id"], "due_date": "2027-01-10", "priority": 2}).json()
    client.post(f"/api/stats/sessions", json={"node_id": task["id"], "day": "2026-12-30", "minutes": 10})
    client.patch(f"/api/nodes/{task['id']}", json={"is_done": True})
    habit = client.post("/api/habits", json={"name": "Read"}).json()
    client.put(f"/api/habits/{habit['id']}/logs/2026-12-30", json={"done": True})
    client.put(f"/api/habits/{habit['id']}/goals/2026/12", json={"target": 20})
    client.patch(f"/api/habits/{habit['id']}/settings", json={"category": "Mind"})
    client.post("/api/actions/capture_inbox", json={"text": "later"})
    client.post("/api/actions/schedule_task", json={"node_id": task["id"], "day": "2027-01-04", "start_time": "08:00", "end_time": "09:00"})
    client.put("/api/settings/nvidia", json={"api_key": "nvapi-secret-123456", "is_default": True})


def content(client):
    """The data without ids and export time, for comparison."""
    data = client.get("/api/backup").json()["data"]
    nodes = {r["id"]: r["title"] for r in data["nodes"]}
    habits = {r["id"]: r["name"] for r in data["habits"]}
    ids = ("id", "parent_id", "node_id", "habit_id")
    return {table: sorted(json.dumps({**{k: v for k, v in row.items() if k not in ids},
                                      "of": nodes.get(row.get("node_id") or row.get("parent_id")), "habit": habits.get(row.get("habit_id"))},
                                     sort_keys=True) for row in rows) for table, rows in data.items()}


def test_every_table_is_classified():
    assert set(SQLModel.metadata.tables) == set(backup.INCLUDED) | backup.EXCLUDED


def test_export_has_no_secrets(alice):
    fill(alice)
    text = alice.get("/api/backup").text
    assert "nvapi" not in text and "password" not in text and "encrypted" not in text and "alice@" not in text


def test_replace_round_trip_keeps_everything(alice, bob):
    fill(alice)
    node(bob, "bob's", "task")
    saved, before = alice.get("/api/backup").text, content(alice)
    node(alice, "made later", "task")
    send(alice, "/api/backup/restore?mode=replace", saved, 400)  # needs the confirmation word
    assert send(alice, "/api/backup/restore?mode=replace&confirm=REPLACE", saved)["nodes"] == 2
    assert content(alice) == before
    tree = alice.get("/api/tree").json()
    assert tree[0]["total_seconds"] == 600 and tree[0]["children"][0]["is_done"]
    assert [n["title"] for n in bob.get("/api/tree").json()] == ["bob's"]


def test_add_keeps_current_data_and_other_accounts_can_import(alice, bob):
    fill(alice)
    saved = alice.get("/api/backup").text
    send(alice, "/api/backup/restore", saved)
    titles = [n["title"] for n in alice.get("/api/tree").json()]
    assert titles[0] == "=Study" and titles[1].startswith("Restored ")
    assert [h["name"] for h in alice.get("/api/habits").json()] == ["Read", "Read (restored)"]
    send(bob, "/api/backup/restore", saved)
    assert len(bob.get("/api/habits").json()) == 1 and len(alice.get("/api/habits").json()) == 2


def test_invalid_files_change_nothing(alice):
    fill(alice)
    good, before = alice.get("/api/backup").json(), content(alice)

    def broken(change):
        copy = json.loads(json.dumps(good))
        change(copy)
        return copy

    for data in ("not json", [1], {}, broken(lambda d: d.update(version=99)),
                 broken(lambda d: d["data"].pop("nodes")),
                 broken(lambda d: d["data"]["timer_sessions"][0].update(node_id=999)),
                 broken(lambda d: d["data"]["nodes"][0].update(parent_id=d["data"]["nodes"][0]["id"])),
                 broken(lambda d: d["data"]["habit_logs"].append(d["data"]["habit_logs"][0]))):
        send(alice, "/api/backup/restore?mode=replace&confirm=REPLACE", data, 422)
    assert content(alice) == before


def test_running_timer_blocks_replace(alice):
    task = node(alice, "T", "task")
    saved = alice.get("/api/backup").text
    alice.post("/api/timers/start", json={"node_id": task["id"]})
    send(alice, "/api/backup/restore?mode=replace&confirm=REPLACE", saved, 409)
    assert alice.get("/api/timers/current").json()


def test_old_script_backup_is_accepted(alice):
    old = {"users": [{"id": 1}], "habits": [], "habit_logs": [], "timer_sessions": [],
           "nodes": [{"id": 4, "user_id": 1, "parent_id": None, "node_type": "task", "title": "old",
                      "is_done": False, "position": 0, "total_seconds": 0,
                      "created_at": "2026-12-01 10:00:00+00:00"}]}
    assert send(alice, "/api/backup/check", old)["nodes"] == 1
    send(alice, "/api/backup/restore", old)


def test_csv(alice):
    fill(alice)
    for kind in backup.CSV_KINDS:
        r = alice.get(f"/api/backup/csv/{kind}?tz_offset=345")
        assert r.status_code == 200 and len(r.text.splitlines()) >= 2, kind
    assert "'=Study / Compiler" in alice.get("/api/backup/csv/tasks").text
