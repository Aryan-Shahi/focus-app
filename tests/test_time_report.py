from tests.conftest import node


def task(client, title, estimate=None, parent=None, minutes=(), done=False):
    t = client.post("/api/actions/create_task",
                    json={"title": title, "estimate_minutes": estimate, "parent_id": parent}).json()
    for m in minutes:
        r = client.post("/api/stats/sessions", json={"node_id": t["id"], "day": "2026-12-30", "minutes": m})
        assert r.status_code < 300, r.text
    if done:
        client.post("/api/actions/complete_task", json={"task_id": t["id"]})
    return t["id"]


def report(client, node_id):
    return client.get(f"/api/time/tasks/{node_id}?tz_offset=345").json()


def test_difference_history_and_similar(alice):
    task(alice, "Study Compiler Design", 60, minutes=(100,), done=True)
    new = task(alice, "Compiler design revision", 120, minutes=(100, 60))
    r = report(alice, new)
    assert (r["actual_seconds"], r["difference_seconds"], r["percent"], r["state"]) == (9600, 2400, 33, "over")
    assert r["session_count"] == 2 and r["history"] == [{"date": "2026-12-30", "seconds": 9600}]
    assert r["similar"]["count"] == 1 and r["similar"]["average_seconds"] == 6000
    assert r["similar"]["basis"] == "similar titles"


def test_unfinished_is_not_under_and_missing_values(alice):
    open_task = task(alice, "a", 60, minutes=(10,))
    assert report(alice, open_task)["state"] == "in_progress"
    assert report(alice, task(alice, "b", minutes=(10,)))["state"] is None
    assert report(alice, task(alice, "c", 60))["percent"] is None


def test_running_time_is_separate_and_folder_fallback(alice):
    folder = node(alice, "F")["id"]
    task(alice, "alpha", parent=folder, minutes=(20,), done=True)
    t = task(alice, "omega", 30, parent=folder)
    alice.post("/api/timers/start", json={"node_id": t})
    r = report(alice, t)
    assert r["actual_seconds"] == 0 and "running_seconds" in r
    assert r["similar"]["basis"] == "same folder" and r["similar"]["average_seconds"] == 1200


def test_overview_and_privacy(alice, bob):
    t = task(alice, "x", 10, minutes=(20,), done=True)
    task(alice, "y", 10, minutes=(5,), done=True)
    task(alice, "unfinished", 10, minutes=(5,))
    o = alice.get("/api/time/overview").json()
    assert o["count"] == 2 and o["median_ratio"] == 1.25
    assert bob.get("/api/time/overview").json()["count"] == 0
    assert bob.get(f"/api/time/tasks/{t}").status_code == 404
