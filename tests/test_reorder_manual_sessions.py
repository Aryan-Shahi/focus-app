from datetime import date, timedelta

from tests.conftest import node


def titles(client, parent_id=None):
    params = {"parent_id": parent_id} if parent_id else {}
    return [n["title"] for n in client.get("/api/nodes", params=params).json()]


def test_reorder_up_down_and_edges(alice, bob):
    a, b, c = (node(alice, t) for t in "ABC")
    assert alice.post(f"/api/nodes/{c['id']}/reorder", json={"direction": "up"}).json() == {"moved": True}
    assert titles(alice) == ["A", "C", "B"]
    alice.post(f"/api/nodes/{a['id']}/reorder", json={"direction": "down"})
    assert titles(alice) == ["C", "A", "B"]
    assert alice.post(f"/api/nodes/{c['id']}/reorder", json={"direction": "up"}).json() == {"moved": False}  # already first
    assert alice.post(f"/api/nodes/{b['id']}/reorder", json={"direction": "down"}).json() == {"moved": False}  # already last
    assert alice.post(f"/api/nodes/{a['id']}/reorder", json={"direction": "sideways"}).status_code == 422
    assert bob.post(f"/api/nodes/{a['id']}/reorder", json={"direction": "up"}).status_code == 404
    kid1, kid2 = node(alice, "k1", "task", a["id"]), node(alice, "k2", "task", a["id"])
    alice.post(f"/api/nodes/{kid2['id']}/reorder", json={"direction": "up"})
    assert titles(alice, a["id"]) == ["k2", "k1"] and titles(alice) == ["C", "A", "B"]  # only siblings are affected


def test_manual_session_add_edit_and_stats(alice, bob):
    t = node(alice, "Task", "task")
    day = (date.today() - timedelta(days=1)).isoformat()
    r = alice.post("/api/stats/sessions", json={"node_id": t["id"], "day": day, "start": "20:30", "minutes": 45, "tz_offset": 345})
    assert r.status_code == 201 and r.json()["duration_seconds"] == 2700
    assert alice.get(f"/api/nodes/{t['id']}").json()["total_seconds"] == 2700
    recent = alice.get("/api/stats/recent", params={"tz_offset": 345}).json()
    assert recent[0]["started_local"] == f"{day} 20:30" and recent[0]["duration_seconds"] == 2700  # shown exactly as entered
    sid = r.json()["id"]
    assert alice.patch(f"/api/stats/sessions/{sid}", json={"minutes": 10}).json()["duration_seconds"] == 600
    assert alice.get(f"/api/nodes/{t['id']}").json()["total_seconds"] == 600
    assert alice.get("/api/stats/summary", params={"tz_offset": 345}).json()["totals"]["all_time"] == 600
    assert alice.post("/api/stats/recompute").json()["fixed"] == 0  # stored total already matches the sessions
    assert bob.patch(f"/api/stats/sessions/{sid}", json={"minutes": 5}).status_code == 404
    assert bob.post("/api/stats/sessions", json={"node_id": t["id"], "day": day, "minutes": 5}).status_code == 404


def test_manual_session_validation(alice):
    t, f = node(alice, "Task", "task"), node(alice, "Folder")
    day = (date.today() - timedelta(days=1)).isoformat()
    post = lambda **kw: alice.post("/api/stats/sessions", json={"day": day, "minutes": 10, **kw}).status_code
    assert post(node_id=f["id"]) == 400  # folders cannot hold time
    assert post(node_id=t["id"], start="25:99") == 400
    assert post(node_id=t["id"], minutes=0) == 422 and post(node_id=t["id"], minutes=2000) == 422
    future = (date.today() + timedelta(days=2)).isoformat()
    assert alice.post("/api/stats/sessions", json={"node_id": t["id"], "day": future, "minutes": 10}).status_code == 400
    alice.post("/api/timers/start", json={"node_id": t["id"]})
    running = alice.get("/api/timers/current").json()["id"]
    assert alice.patch(f"/api/stats/sessions/{running}", json={"minutes": 5}).status_code == 400
