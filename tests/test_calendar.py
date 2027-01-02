from tests.conftest import node
from tests.test_inbox import act, undo_last

DAY = {"day": "2027-01-04", "start_time": "08:00", "end_time": "09:00"}


def view(client, start="2027-01-04", end="2027-01-10"):
    r = client.get(f"/api/calendar?start={start}&end={end}&today=2027-01-02")
    assert r.status_code == 200, r.text
    return r.json()


def test_schedule_move_and_deadline_untouched(alice):
    folder = node(alice, "Study")["id"]
    t = act(alice, "create_task", title="Compiler", parent_id=folder, due_date="2027-01-08")
    assert [u["node_id"] for u in view(alice)["unscheduled"]] == [t["id"]]
    b = act(alice, "schedule_task", node_id=t["id"], **DAY)
    act(alice, "schedule_task", kind="break", day="2027-01-04", start_time="09:00", end_time="09:15")
    v = view(alice)
    assert [x["kind"] for x in v["blocks"]] == ["work", "break"] and v["unscheduled"] == []
    assert v["blocks"][0]["task"]["folder"] == "Study" and v["deadlines"][0]["due_date"] == "2027-01-08"
    act(alice, "update_block", block_id=b["id"], day="2027-01-06")
    assert alice.get(f"/api/nodes/{t['id']}").json()["due_date"] == "2027-01-08"
    undo_last(alice)
    assert view(alice)["blocks"][0]["day"] == "2027-01-04"


def test_validation_remove_undo_and_task_delete(alice):
    for bad in ({"title": "x", "end_time": "07:00"}, {"title": ""}, {"title": "x", "start_time": "9:00"}):
        act(alice, "schedule_task", 422, **{**DAY, **bad})
    act(alice, "schedule_task", 400, node_id=node(alice, "F")["id"], **DAY)
    b = act(alice, "schedule_task", title="Reading", **DAY)
    act(alice, "unschedule", block_id=b["id"])
    assert view(alice)["blocks"] == []
    undo_last(alice)
    assert view(alice)["blocks"][0]["title"] == "Reading"
    t = node(alice, "gone", "task")["id"]
    act(alice, "schedule_task", node_id=t, **DAY)
    alice.delete(f"/api/nodes/{t}")
    assert len(view(alice)["blocks"]) == 1
    assert alice.get("/api/calendar?start=2027-01-01&end=2027-06-01&today=2027-01-01").status_code == 422


def test_private(alice, bob):
    t = node(alice, "T", "task")["id"]
    b = act(alice, "schedule_task", node_id=t, **DAY)
    assert view(bob)["blocks"] == []
    act(bob, "schedule_task", 404, node_id=t, **DAY)
    act(bob, "update_block", 404, block_id=b["id"], title="x")
    act(bob, "unschedule", 404, block_id=b["id"])


def test_month_grid_range_is_allowed(alice):
    act(alice, "schedule_task", title="late", day="2027-02-07", start_time="08:00", end_time="09:00")
    assert len(view(alice, "2026-12-28", "2027-02-07")["blocks"]) == 1  # six weeks
