from tests.conftest import node
from tests.test_backup import send


def act(client, name, code=200, query="", **params):
    r = client.post(f"/api/actions/{name}{query}", json=params)
    assert r.status_code == code, r.text
    return r.json()


def inbox(client, status="open"):
    return client.get(f"/api/inbox?status={status}").json()


def undo_last(client, code=200):
    entry = client.get("/api/actions/history").json()[0]["id"]
    assert client.post(f"/api/actions/history/{entry}/undo").status_code == code


def test_capture_and_organize(alice):
    item = act(alice, "capture_inbox", text="Revise parsing\nchapters 3 and 4")
    assert item["kind"] == "note" and inbox(alice)[0]["status"] == "open"
    act(alice, "capture_inbox", 422, text="   ")
    folder = node(alice, "F")["id"]
    done = act(alice, "organize_inbox", item_id=item["id"], parent_id=folder, priority=2, due_date="2027-02-01")
    task = alice.get(f"/api/nodes/{done['node_id']}").json()
    assert (task["title"], task["parent_id"], task["priority"]) == ("Revise parsing", folder, 2)
    assert "chapters 3 and 4" in task["notes"] and inbox(alice) == []
    act(alice, "organize_inbox", 409, item_id=item["id"])
    undo_last(alice)
    assert inbox(alice)[0]["node_id"] is None and len(alice.get("/api/nodes").json()) == 1


def test_archive_delete_needs_confirmation_and_undo(alice):
    item = act(alice, "capture_inbox", text="idea", kind="idea")
    act(alice, "update_inbox", item_id=item["id"], status="archived")
    assert inbox(alice) == [] and len(inbox(alice, "archived")) == 1
    act(alice, "delete_inbox", 409, item_id=item["id"])
    act(alice, "delete_inbox", query="?confirm=true", item_id=item["id"])
    assert inbox(alice, "archived") == []
    undo_last(alice)
    assert inbox(alice, "archived")[0]["text"] == "idea"


def test_private(alice, bob):
    item = act(alice, "capture_inbox", text="secret")
    assert inbox(bob) == []
    for name in ("update_inbox", "organize_inbox"):
        act(bob, name, 404, item_id=item["id"])
    act(bob, "delete_inbox", 404, query="?confirm=true", item_id=item["id"])


def test_backup_keeps_inbox_and_old_files_leave_it_alone(alice):
    item = act(alice, "capture_inbox", text="one")
    act(alice, "organize_inbox", item_id=item["id"])
    act(alice, "capture_inbox", text="two")
    saved = alice.get("/api/backup").json()
    send(alice, "/api/backup/restore?mode=replace&confirm=REPLACE", saved)
    assert [i["text"] for i in inbox(alice)] == ["two"]
    assert inbox(alice, "converted")[0]["node_id"] == alice.get("/api/nodes").json()[0]["id"]
    del saved["data"]["inbox_items"]  # as made by step 42 or 43
    send(alice, "/api/backup/restore?mode=replace&confirm=REPLACE", saved)
    assert [i["text"] for i in inbox(alice)] == ["two"]
    assert "one" in alice.get("/api/backup/csv/inbox").text
