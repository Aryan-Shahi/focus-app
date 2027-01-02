"""schedule_task, update_block, unschedule. None of these touches a deadline."""
from datetime import date, datetime, timezone
from typing import Literal, Optional

from fastapi import HTTPException
from pydantic import Field
from sqlmodel import Session

from app.actions import Outcome, register
from app.actions.tasks import Input, TIME_PATTERN, as_json, get_item
from app.models import Node, ScheduleBlock

Kind = Literal["work", "break"]
FIELDS = ("kind", "node_id", "title", "day", "start_time", "end_time", "created_at")


class Schedule(Input):
    """A planned focus session (for a task, or just a title) or a break."""

    kind: Kind = "work"
    node_id: Optional[int] = None
    title: str = Field(default="", max_length=200)
    day: date
    start_time: str = Field(pattern=TIME_PATTERN)
    end_time: str = Field(pattern=TIME_PATTERN)


class UpdateBlock(Input):
    block_id: int
    kind: Kind = None
    node_id: Optional[int] = None
    title: str = Field(default=None, max_length=200)
    day: date = None
    start_time: str = Field(default=None, pattern=TIME_PATTERN)
    end_time: str = Field(default=None, pattern=TIME_PATTERN)


class Unschedule(Input):
    block_id: int


def state(block: ScheduleBlock) -> dict:
    return {f: as_json(getattr(block, f)) for f in FIELDS}


def check(session: Session, block: ScheduleBlock):
    if block.end_time <= block.start_time:
        raise HTTPException(status_code=422, detail="The end time must be after the start time (same day)")
    if block.kind == "break":
        block.node_id = None
        block.title = block.title or "Break"
    elif block.node_id is not None:
        get_item(session, block.node_id)  # must be this user's task or unit
    elif not block.title:
        raise HTTPException(status_code=422, detail="Choose a task or type a title")


def get_block(session: Session, block_id: int) -> ScheduleBlock:
    block = session.get(ScheduleBlock, block_id)
    if block is None:
        raise HTTPException(status_code=404, detail="Calendar entry not found")
    return block


def schedule(session: Session, data: Schedule) -> Outcome:
    block = ScheduleBlock(**data.model_dump())
    check(session, block)
    session.add(block)
    session.flush()
    return Outcome(block, block.id, {}, state(block))


def update_block(session: Session, data: UpdateBlock) -> Outcome:
    block = get_block(session, data.block_id)
    before = state(block)
    for field, value in data.model_dump(exclude_unset=True, exclude={"block_id"}).items():
        setattr(block, field, value)
    check(session, block)
    session.add(block)
    after = state(block)
    keys = [k for k in FIELDS if before[k] != after[k]]
    return Outcome(block, block.id, {k: before[k] for k in keys}, {k: after[k] for k in keys})


def unschedule(session: Session, data: Unschedule) -> Outcome:
    block = get_block(session, data.block_id)
    before = state(block)
    session.delete(block)
    return Outcome(None, data.block_id, before, {})


def unchanged(session: Session, log) -> ScheduleBlock:
    block = session.get(ScheduleBlock, log.target_id)
    if block is None or any(state(block)[k] != v for k, v in log.after.items()):
        raise HTTPException(status_code=409, detail="The entry changed or was deleted since then")
    return block


def undo_schedule(session: Session, log):
    session.delete(unchanged(session, log))


def undo_update(session: Session, log):
    block = unchanged(session, log)
    for field, value in log.before.items():
        setattr(block, field, date.fromisoformat(value) if field == "day" else value)
    if block.node_id is not None and session.get(Node, block.node_id) is None:
        raise HTTPException(status_code=409, detail="Its task was deleted")
    session.add(block)


def undo_unschedule(session: Session, log):
    saved = dict(log.before)
    if saved["node_id"] is not None and session.get(Node, saved["node_id"]) is None:
        raise HTTPException(status_code=409, detail="Its task was deleted")
    saved["day"] = date.fromisoformat(saved["day"])
    saved["created_at"] = datetime.fromisoformat(saved["created_at"]).replace(tzinfo=timezone.utc)
    session.add(ScheduleBlock(**saved))


register("schedule_task", "Plan a work session (task or title) or a break at a date and time",
         Schedule, schedule, undo_schedule)
register("update_block", "Move or edit a calendar entry", UpdateBlock, update_block, undo_update)
register("unschedule", "Remove a calendar entry (the task and its deadline stay)",
         Unschedule, unschedule, undo_unschedule)
