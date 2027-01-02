"""create_task, update_task, complete_task."""
from datetime import date, datetime, timezone
from typing import Optional

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session, select

from app.actions import Outcome, register
from app.models import Node, TimerSession, utcnow
from app.routers.nodes import get_node_or_404, next_position

ITEM_TYPES = ("task", "unit")
TIME_PATTERN = r"^([01]\d|2[0-3]):[0-5]\d$"
# Fields that history records and undo restores.
TRACKED = ("title", "is_done", "completed_at", "priority", "due_date", "due_time",
           "estimate_minutes", "notes")


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CreateTask(Input):
    title: str = Field(min_length=1, max_length=200)
    parent_id: Optional[int] = None
    priority: int = Field(default=0, ge=0, le=3)
    due_date: Optional[date] = None
    due_time: Optional[str] = Field(default=None, pattern=TIME_PATTERN)
    estimate_minutes: Optional[int] = Field(default=None, ge=1, le=100000)
    notes: str = Field(default="", max_length=5000)


class UpdateTask(Input):
    """Only the fields that are sent change. Sending null clears a deadline or estimate."""

    task_id: int
    title: str = Field(default=None, min_length=1, max_length=200)
    priority: int = Field(default=None, ge=0, le=3)
    due_date: Optional[date] = None
    due_time: Optional[str] = Field(default=None, pattern=TIME_PATTERN)
    estimate_minutes: Optional[int] = Field(default=None, ge=1, le=100000)
    notes: str = Field(default=None, max_length=5000)


class CompleteTask(Input):
    task_id: int
    done: bool = True


def as_json(value):
    """Dates and times as text. Times are written as UTC without a zone, so databases that
    drop the zone (SQLite) and keep it (PostgreSQL) compare the same."""
    if isinstance(value, datetime):
        if value.tzinfo:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value.isoformat()
    return value.isoformat() if isinstance(value, date) else value


def from_json(field: str, value):
    if value is None:
        return None
    if field == "due_date":
        return date.fromisoformat(value)
    if field == "completed_at":
        return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)
    return value


def snapshot(node: Node) -> dict:
    return {field: as_json(getattr(node, field)) for field in TRACKED}


def changed(node: Node, before: dict) -> Outcome:
    after = snapshot(node)
    keys = [k for k in TRACKED if before[k] != after[k]]
    return Outcome(node, node.id, {k: before[k] for k in keys}, {k: after[k] for k in keys})


def get_item(session: Session, node_id: int) -> Node:
    node = get_node_or_404(session, node_id)
    if node.node_type not in ITEM_TYPES:
        raise HTTPException(status_code=400, detail="That is a folder, not a task")
    return node


def check_deadline(node: Node):
    if node.due_time and not node.due_date:
        raise HTTPException(status_code=422, detail="A deadline time needs a deadline date")


def create_task(session: Session, data: CreateTask) -> Outcome:
    if data.parent_id is not None:
        if get_node_or_404(session, data.parent_id).node_type == "task":
            raise HTTPException(status_code=400, detail="A task cannot contain other items")
    node = Node(node_type="task", position=next_position(session, data.parent_id), **data.model_dump())
    check_deadline(node)
    session.add(node)
    session.flush()
    return Outcome(node, node.id, {}, snapshot(node))


def update_task(session: Session, data: UpdateTask) -> Outcome:
    node = get_item(session, data.task_id)
    before = snapshot(node)
    changes = data.model_dump(exclude_unset=True, exclude={"task_id"})
    if "due_date" in changes and changes["due_date"] is None:
        changes.setdefault("due_time", None)  # no date, so no time either
    for field, value in changes.items():
        setattr(node, field, value)
    check_deadline(node)
    session.add(node)
    return changed(node, before)


def complete_task(session: Session, data: CompleteTask) -> Outcome:
    node = get_item(session, data.task_id)
    before = snapshot(node)
    if node.is_done != data.done:
        node.is_done = data.done
        node.completed_at = utcnow() if data.done else None
        session.add(node)
    return changed(node, before)


def unchanged_since(session: Session, log) -> Node:
    node = session.get(Node, log.target_id)
    if node is None or any(snapshot(node)[k] != v for k, v in log.after.items()):
        raise HTTPException(status_code=409, detail="The item changed or was deleted since then")
    return node


def undo_change(session: Session, log):
    node = unchanged_since(session, log)
    for field, value in log.before.items():
        setattr(node, field, from_json(field, value))
    session.add(node)


def undo_create(session: Session, log):
    node = unchanged_since(session, log)
    if session.exec(select(TimerSession).where(TimerSession.node_id == node.id)).first():
        raise HTTPException(status_code=409, detail="Time has been recorded on this task; delete it by hand")
    session.delete(node)


register("create_task", "Create a task, optionally with deadline, priority and estimate",
         CreateTask, create_task, undo_create)
register("update_task", "Edit a task's title, deadline, priority, estimate or notes",
         UpdateTask, update_task, undo_change)
register("complete_task", "Mark a task done or not done", CompleteTask, complete_task, undo_change)
