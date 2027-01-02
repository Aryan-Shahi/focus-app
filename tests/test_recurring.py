from datetime import date, timedelta

from app.models import Recurrence
from app.recurrence import days_between
from tests.conftest import node
from tests.test_backup import send
from tests.test_inbox import act, undo_last

TODAY = date.today()


def day(offset):
    return (TODAY + timedelta(offset)).isoformat()


def create(client, **values):
    body = {"title": "Study", "freq": "daily", "start_date": day(0), "today": day(0), **values}
    return act(client, "create_recurring_task", **body)["id"]


def update(client, rid, **values):
    return act(client, "update_recurring_task", recurrence_id=rid, today=day(0), **values)


def tasks(client):
    def walk(nodes):
        for n in nodes:
            yield n
            yield from walk(n["children"])

    return sorted((n["due_date"], n["title"], n["is_done"]) for n in walk(client.get("/api/tree").json())
                  if n["node_type"] == "task")


def sync(client, today=None):
    assert client.post(f"/api/recurrences/sync?today={today or day(0)}").status_code == 204


def test_rules():
    def days(**kw):
        r = Recurrence(title="x", start_date=date(2027, 1, 31), **kw)
        return [d.isoformat()[5:] for d in days_between(r, date(2027, 1, 1), date(2027, 4, 30))]

    assert days(freq="monthly") == ["01-31", "02-28", "03-31", "04-30"]
    assert days(freq="daily", interval=30) == ["01-31", "03-02", "04-01"]
    assert days(freq="weekly", weekdays="0,2", interval=2, end_date=date(2027, 2, 20)) == ["02-08", "02-10"]
    assert days(freq="dates", dates="2027-02-03,2027-03-04") == ["02-03", "03-04"]


def test_completion_and_repeat_sync_never_duplicate(alice):
    create(alice)
    only = alice.get("/api/nodes").json()[0]
    alice.patch(f"/api/nodes/{only['id']}", json={"is_done": True})
    sync(alice)
    sync(alice)
    assert tasks(alice) == [(day(0), "Study", True)]
    alice.delete(f"/api/nodes/{only['id']}")
    sync(alice)
    assert tasks(alice) == []  # a deleted day stays deleted
    assert alice.post(f"/api/recurrences/sync?today={day(30)}").status_code == 422


def test_missed_days(alice):
    create(alice, start_date=day(-3))
    assert [t[0] for t in tasks(alice)] == [day(0)]
    assert [o["status"] for o in alice.get("/api/recurrences").json()[0]["recent"]] == ["created"] + ["missed"] * 3
    create(alice, title="Bill", start_date=day(-2), keep_missed=True)
    assert [t[0] for t in tasks(alice) if t[1] == "Bill"] == [day(-2), day(-1), day(0)]


def test_old_untouched_day_is_replaced_but_worked_ones_stay(alice):
    create(alice, start_date=day(-1), today=day(-1))
    create(alice, title="Worked", start_date=day(-1), today=day(-1))
    worked = next(n for n in alice.get("/api/nodes").json() if n["title"] == "Worked")
    alice.post("/api/stats/sessions", json={"node_id": worked["id"], "day": day(-1), "minutes": 5})
    sync(alice)
    assert tasks(alice) == [(day(-1), "Worked", False), (day(0), "Study", False), (day(0), "Worked", False)]


def test_edit_future_pause_end_delete(alice):
    folder = node(alice, "F")["id"]
    rid = create(alice, parent_id=folder)
    update(alice, rid, title="Revise")
    assert tasks(alice) == [(day(0), "Revise", False)]
    update(alice, rid, paused=True)
    assert alice.get(f"/api/calendar?start={day(0)}&end={day(3)}&today={day(0)}").json()["repeats"] == []
    update(alice, rid, paused=False)
    repeats = alice.get(f"/api/calendar?start={day(0)}&end={day(3)}&today={day(0)}").json()["repeats"]
    assert [r["day"] for r in repeats] == [day(1), day(2), day(3)]
    update(alice, rid, end_date=day(0))
    act(alice, "delete_recurring_task", 409, recurrence_id=rid)
    act(alice, "delete_recurring_task", query="?confirm=true", recurrence_id=rid)
    assert len(tasks(alice)) == 1 and alice.get("/api/recurrences").json() == []


def test_one_day_edit_skip_and_undo(alice):
    rid = create(alice)
    act(alice, "skip_occurrence", recurrence_id=rid, day=day(1))
    act(alice, "add_occurrence", recurrence_id=rid, day=day(2))
    act(alice, "add_occurrence", 409, recurrence_id=rid, day=day(2))
    assert [t[0] for t in tasks(alice)] == [day(0), day(2)]
    sync(alice, day(1))
    assert [t[0] for t in tasks(alice)] == [day(0), day(2)]
    create(alice, title="Undo me")
    undo_last(alice)
    assert [t[1] for t in tasks(alice)] == ["Study", "Study"]
    act(alice, "create_recurring_task", 422, title="x", freq="weekly", start_date=day(0), today=day(0))


def test_private_and_backup(alice, bob):
    rid = create(alice, parent_id=node(alice, "F")["id"])
    assert bob.get("/api/recurrences").json() == []
    act(bob, "update_recurring_task", 404, recurrence_id=rid, today=day(0), title="x")
    sync(bob)
    assert tasks(bob) == []
    saved = alice.get("/api/backup").json()
    send(alice, "/api/backup/restore?mode=replace&confirm=REPLACE", saved)
    sync(alice)
    assert len(tasks(alice)) == 1 and alice.get("/api/recurrences").json()[0]["paused"] is False
    send(alice, "/api/backup/restore", saved)
    assert [r["paused"] for r in alice.get("/api/recurrences").json()] == [False, True]
