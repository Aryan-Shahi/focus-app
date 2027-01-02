"""capture_inbox, update_inbox, organize_inbox, delete_inbox."""
from datetime import date, timezone, datetime
from typing import Literal, Optional

from fastapi import HTTPException
from pydantic import Field
from sqlmodel import Session

from app.actions import Outcome, register
from app.actions.tasks import CreateTask, Input, TIME_PATTERN, as_json, create_task, snapshot, undo_create
from app.models import InboxItem, Node

Kind = Literal["task", "idea", "reminder", "note", "remember", "plan"]
FIELDS = ("text", "kind", "status", "node_id", "created_at")


class Capture(Input):
    text: str = Field(min_length=1, max_length=5000)
    kind: Kind = "note"


class UpdateInbox(Input):
    item_id: int
    text: str = Field(default=None, min_length=1, max_length=5000)
    kind: Kind = None
    status: Literal["open", "archived"] = None


class Organize(Input):
    """Turns an inbox item into a task, optionally in a folder and with details."""

    item_id: int
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    parent_id: Optional[int] = None
    priority: int = Field(default=0, ge=0, le=3)
    due_date: Optional[date] = None
    due_time: Optional[str] = Field(default=None, pattern=TIME_PATTERN)
    estimate_minutes: Optional[int] = Field(default=None, ge=1, le=100000)


class DeleteInbox(Input):
    item_id: int


def state(item: InboxItem) -> dict:
    return {f: as_json(getattr(item, f)) for f in FIELDS}


def get_item(session: Session, item_id: int) -> InboxItem:
    item = session.get(InboxItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Inbox item not found")
    return item


def capture(session: Session, data: Capture) -> Outcome:
    item = InboxItem(text=data.text, kind=data.kind)
    session.add(item)
    session.flush()
    return Outcome(item, item.id, {}, state(item))


def update_inbox(session: Session, data: UpdateInbox) -> Outcome:
    item = get_item(session, data.item_id)
    changes = data.model_dump(exclude_unset=True, exclude={"item_id"})
    if item.status == "converted" and "status" in changes:
        raise HTTPException(status_code=409, detail="This item is already a task")
    before = state(item)
    for field, value in changes.items():
        setattr(item, field, value)
    session.add(item)
    after = state(item)
    keys = [k for k in FIELDS if before[k] != after[k]]
    return Outcome(item, item.id, {k: before[k] for k in keys}, {k: after[k] for k in keys})


def organize(session: Session, data: Organize) -> Outcome:
    item = get_item(session, data.item_id)
    if item.status == "converted":
        raise HTTPException(status_code=409, detail="This item is already a task")
    lines = item.text.splitlines()
    title = data.title or lines[0].strip()[:200]
    notes = item.text if item.text != title else ""  # nothing typed is lost
    task = create_task(session, CreateTask(title=title, notes=notes, **data.model_dump(
        exclude={"item_id", "title"}))).result
    before = {"status": item.status, "node_id": item.node_id}
    item.status, item.node_id = "converted", task.id
    session.add(item)
    return Outcome(item, item.id, before,
                   {"status": "converted", "node_id": task.id, "task": snapshot(task)})


def delete_inbox(session: Session, data: DeleteInbox) -> Outcome:
    item = get_item(session, data.item_id)
    before = state(item)
    session.delete(item)
    return Outcome(None, data.item_id, before, {})


def unchanged(session: Session, item_id: int, expected: dict) -> InboxItem:
    item = session.get(InboxItem, item_id)
    if item is None or any(state(item)[k] != v for k, v in expected.items()):
        raise HTTPException(status_code=409, detail="The item changed or was deleted since then")
    return item


def undo_capture(session: Session, log):
    session.delete(unchanged(session, log.target_id, log.after))


def undo_update(session: Session, log):
    item = unchanged(session, log.target_id, log.after)
    for field, value in log.before.items():
        setattr(item, field, value)
    session.add(item)


def undo_organize(session: Session, log):
    item = unchanged(session, log.target_id, {k: log.after[k] for k in ("status", "node_id")})
    # reuse the task rules: refuse if the task was edited or has recorded time
    created = type("Log", (), {"target_id": log.after["node_id"], "after": log.after["task"]})
    item.status, item.node_id = log.before["status"], log.before["node_id"]
    session.add(item)
    session.flush()
    undo_create(session, created)


def undo_delete(session: Session, log):
    saved = dict(log.before)
    saved["created_at"] = datetime.fromisoformat(saved["created_at"]).replace(tzinfo=timezone.utc)
    if saved["node_id"] is not None and session.get(Node, saved["node_id"]) is None:
        saved["node_id"] = None
    session.add(InboxItem(**saved))  # a new id: the old one may have been reused


register("capture_inbox", "Save a thought, task or reminder to the inbox", Capture, capture, undo_capture)
register("update_inbox", "Edit, archive or reopen an inbox item", UpdateInbox, update_inbox, undo_update)
register("organize_inbox", "Turn an inbox item into a task with folder, deadline and priority",
         Organize, organize, undo_organize)
register("delete_inbox", "Delete an inbox item", DeleteInbox, delete_inbox, undo_delete, destructive=True)
