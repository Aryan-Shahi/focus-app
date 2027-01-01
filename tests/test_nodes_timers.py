from sqlmodel import Session

from app.database import engine
from app.models import Node
from tests.conftest import node


def test_hierarchy_rules(alice):
    f = node(alice, "College")
    t = node(alice, "Task", "task", f["id"])
    assert alice.post("/api/nodes", json={"title": "x", "node_type": "task", "parent_id": t["id"]}).status_code == 400
    assert alice.post("/api/nodes", json={"title": "x", "node_type": "nope"}).status_code == 422
    assert alice.post("/api/nodes", json={"title": "x", "node_type": "task", "parent_id": 999}).status_code == 404


def test_tree_progress_and_rollup(alice):
    f = node(alice, "F"); sub = node(alice, "Sub", "folder", f["id"])
    a = node(alice, "A", "task", sub["id"]); node(alice, "B", "task", sub["id"]); node(alice, "U", "unit", f["id"])
    alice.patch(f"/api/nodes/{a['id']}", json={"is_done": True})
    with Session(engine) as s:  # give task A 100 seconds of time
        s.get(Node, a["id"]).total_seconds = 100
        s.commit()
    top = alice.get("/api/tree").json()[0]
    assert (top["items_total"], top["items_done"], top["percent_done"], top["percent_left"]) == (3, 1, 33, 67)
    assert top["total_seconds"] == 100 and top["children"][0]["total_seconds"] == 100


def test_move_and_copy(alice):
    f = node(alice, "F"); sub = node(alice, "Sub", "folder", f["id"]); t = node(alice, "T", "task", sub["id"])
    alice.patch(f"/api/nodes/{t['id']}", json={"is_done": True})
    assert alice.post(f"/api/nodes/{f['id']}/move", json={"parent_id": sub["id"]}).status_code == 400
    assert alice.post(f"/api/nodes/{f['id']}/copy", json={"parent_id": f["id"]}).status_code == 400
    copy = alice.post(f"/api/nodes/{sub['id']}/copy", json={"parent_id": None}).json()
    kids = alice.get("/api/nodes", params={"parent_id": copy["id"]}).json()
    assert [k["title"] for k in kids] == ["T"] and kids[0]["is_done"] is False
    assert alice.post(f"/api/nodes/{sub['id']}/move", json={"parent_id": None}).json()["parent_id"] is None


def test_delete_cascades(alice):
    f = node(alice, "F"); t = node(alice, "T", "task", f["id"])
    assert alice.delete(f"/api/nodes/{f['id']}").status_code == 204
    assert alice.get(f"/api/nodes/{t['id']}").status_code == 404


def test_timer_rules(alice, bob):
    f = node(alice, "F"); t = node(alice, "T", "task", f["id"]); u = node(alice, "U", "unit", f["id"])
    assert alice.post("/api/timers/stop").status_code == 404
    assert alice.post("/api/timers/start", json={"node_id": f["id"]}).status_code == 400
    assert alice.post("/api/timers/start", json={"node_id": t["id"]}).status_code == 201
    assert alice.post("/api/timers/start", json={"node_id": u["id"]}).status_code == 409  # one at a time
    bt = node(bob, "Bob task", "task")
    assert bob.post("/api/timers/start", json={"node_id": bt["id"]}).status_code == 201  # other users unaffected
    assert alice.post("/api/timers/stop").status_code == 200
    assert alice.post("/api/timers/start", json={"node_id": u["id"], "mode": "pomodoro"}).status_code == 201  # units can be timed


def test_pomodoro_cap(alice):
    import time
    t = node(alice, "T", "task")
    alice.post("/api/timers/start", json={"node_id": t["id"], "mode": "pomodoro"})
    time.sleep(1.2)
    done = alice.post("/api/timers/stop", json={"cap_seconds": 1}).json()
    assert done["duration_seconds"] == 1
    assert alice.get(f"/api/nodes/{t['id']}").json()["total_seconds"] == 1
