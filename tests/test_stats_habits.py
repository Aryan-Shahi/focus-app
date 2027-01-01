from datetime import datetime, timezone

from sqlmodel import Session

from app.database import engine
from app.models import TimerSession
from tests.conftest import node, user_id


def seed(client, email):
    """Adds finished sessions. Times are UTC; the tests view them from Nepal time (+345 min)."""
    a, b = node(client, "A", "task"), node(client, "B", "task")
    uid = user_id(email)
    rows = [(a, "2026-12-23T01:00:00", 1800), (a, "2026-12-22T20:30:00", 600), (b, "2026-12-22T10:00:00", 3600),
            (b, "2026-12-14T10:00:00", 1200), (a, "2026-11-30T10:00:00", 900)]
    with Session(engine) as s:
        for n, start, secs in rows:
            t = datetime.fromisoformat(start).replace(tzinfo=timezone.utc)
            s.add(TimerSession(node_id=n["id"], user_id=uid, mode="stopwatch", started_at=t, ended_at=t, duration_seconds=secs))
        s.add(TimerSession(node_id=a["id"], user_id=uid, mode="stopwatch", started_at=datetime(2026, 12, 23, 2, tzinfo=timezone.utc)))  # running: ignored
        s.commit()
    return a, b


def test_summary_numbers_and_timezone(alice):
    seed(alice, "alice@example.com")
    t = alice.get("/api/stats/summary", params={"end": "2026-12-23", "tz_offset": 345}).json()
    assert (t["totals"]["today"], t["totals"]["week"], t["totals"]["month"], t["totals"]["all_time"]) == (2400, 6000, 7200, 8100)
    assert (t["totals"]["sessions"], t["totals"]["active_days"], t["totals"]["longest_session"]) == (5, 4, 3600)
    assert (t["totals"]["current_streak"], t["totals"]["longest_streak"]) == (2, 2)
    assert [w["seconds"] for w in t["weekly"][-2:]] == [1200, 6000] and [m["seconds"] for m in t["monthly"][-2:]] == [900, 7200]
    assert alice.get("/api/stats/summary", params={"end": "2026-12-23", "tz_offset": 0}).json()["totals"]["today"] == 1800


def test_breakdown_drilldown_delete_and_recompute(alice):
    a, b = seed(alice, "alice@example.com")
    q = {"end": "2026-12-23", "tz_offset": 345}
    for period, total in [("day", 2400), ("week", 6000), ("month", 7200), ("all", 8100)]:
        assert alice.get("/api/stats/breakdown", params={**q, "period": period}).json()["total_seconds"] == total
    assert alice.get(f"/api/stats/node/{b['id']}", params=q).json()["total_seconds"] == 4800
    sid = alice.get("/api/stats/recent", params={"tz_offset": 345}).json()[0]["id"]
    assert alice.delete(f"/api/stats/sessions/{sid}").status_code == 204
    assert alice.post("/api/stats/recompute").json()["fixed"] >= 1  # stored totals were never set by the seed
    assert alice.post("/api/stats/recompute").json()["fixed"] == 0
    alice.post("/api/timers/start", json={"node_id": a["id"]})
    running = alice.get("/api/timers/current").json()["id"]
    assert alice.delete(f"/api/stats/sessions/{running}").status_code == 400


def test_habits_logs_and_streaks(alice):
    h1 = alice.post("/api/habits", json={"name": "Read"}).json(); h2 = alice.post("/api/habits", json={"name": "Run"}).json()
    put = lambda h, d, done=True: alice.put(f"/api/habits/{h['id']}/logs/{d}", json={"done": done}).status_code
    assert [put(h1, "2026-12-21"), put(h1, "2026-12-22"), put(h1, "2026-12-22"), put(h2, "2026-12-22")] == [200] * 4  # repeat is harmless
    o = alice.get("/api/habits/overview", params={"end": "2026-12-23"}).json()
    assert len(o["logs"]) == 3 and o["daily"][-2]["count"] == 2
    assert (o["stats"]["current_streak"], o["stats"]["longest_streak"]) == (2, 2)  # today not done yet keeps the streak
    put(h1, "2026-12-22", False)
    assert len(alice.get("/api/habits/overview", params={"end": "2026-12-23"}).json()["logs"]) == 2
    alice.delete(f"/api/habits/{h2['id']}")
    assert len(alice.get("/api/habits/overview", params={"end": "2026-12-23"}).json()["logs"]) == 1
    assert alice.post("/api/habits", json={"name": ""}).status_code == 422
