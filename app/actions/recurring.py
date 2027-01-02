"""create / update / delete recurring task, and add or skip a single day."""
from datetime import date
from typing import Literal, Optional

from fastapi import HTTPException
from pydantic import Field
from sqlmodel import Session, select

from app.actions import Outcome, register
from app.actions.tasks import Input, TIME_PATTERN, as_json, get_item
from app.models import Node, Occurrence, Recurrence
from app.recurrence import generate, occurs, pristine, records, make_task
from app.routers.nodes import get_node_or_404

Freq = Literal["daily", "weekly", "monthly", "dates"]
TEMPLATE = ("title", "parent_id", "priority", "estimate_minutes", "due_time", "notes")
FIELDS = TEMPLATE + ("freq", "interval", "weekdays", "dates", "start_date", "end_date", "keep_missed", "paused",
                     "generated_until")


class CreateRecurring(Input):
    title: str = Field(min_length=1, max_length=200)
    parent_id: Optional[int] = None
    priority: int = Field(default=0, ge=0, le=3)
    estimate_minutes: Optional[int] = Field(default=None, ge=1, le=100000)
    due_time: Optional[str] = Field(default=None, pattern=TIME_PATTERN)
    notes: str = Field(default="", max_length=5000)
    freq: Freq
    interval: int = Field(default=1, ge=1, le=365)
    weekdays: list[int] = Field(default_factory=list, max_length=7)
    dates: list[date] = Field(default_factory=list, max_length=100)
    start_date: date
    end_date: Optional[date] = None
    keep_missed: bool = False
    today: date  # the user's own date


class UpdateRecurring(Input):
    """Changes this and all future days. Finished and edited tasks stay as they are."""

    recurrence_id: int
    title: str = Field(default=None, min_length=1, max_length=200)
    parent_id: Optional[int] = None
    priority: int = Field(default=None, ge=0, le=3)
    estimate_minutes: Optional[int] = Field(default=None, ge=1, le=100000)
    due_time: Optional[str] = Field(default=None, pattern=TIME_PATTERN)
    notes: str = Field(default=None, max_length=5000)
    freq: Freq = None
    interval: int = Field(default=None, ge=1, le=365)
    weekdays: list[int] = Field(default=None, max_length=7)
    dates: list[date] = Field(default=None, max_length=100)
    end_date: Optional[date] = None
    keep_missed: bool = None
    paused: bool = None
    today: date


class OneDay(Input):
    recurrence_id: int
    day: date


class DeleteRecurring(Input):
    recurrence_id: int


def state(r: Recurrence) -> dict:
    return {f: as_json(getattr(r, f)) for f in FIELDS}


def get_series(session: Session, recurrence_id: int) -> Recurrence:
    r = session.get(Recurrence, recurrence_id)
    if r is None:
        raise HTTPException(status_code=404, detail="Repeating task not found")
    return r


def stored(values: dict) -> dict:
    """Lists are kept as comma-separated text."""
    if values.get("weekdays") is not None:
        if any(not 0 <= d <= 6 for d in values["weekdays"]):
            raise HTTPException(status_code=422, detail="Weekdays are 0 (Monday) to 6 (Sunday)")
        values["weekdays"] = ",".join(map(str, sorted(set(values["weekdays"]))))
    if values.get("dates") is not None:
        values["dates"] = ",".join(sorted({d.isoformat() for d in values["dates"]}))
    return values


def check(session: Session, r: Recurrence):
    if r.parent_id is not None and get_node_or_404(session, r.parent_id).node_type == "task":
        raise HTTPException(status_code=400, detail="A task cannot contain other items")
    if r.freq == "weekly" and not r.weekdays:
        raise HTTPException(status_code=422, detail="Choose at least one weekday")
    if r.freq == "dates" and not r.dates:
        raise HTTPException(status_code=422, detail="Choose at least one date")
    if r.freq != "dates" and r.end_date and r.end_date < r.start_date:
        raise HTTPException(status_code=422, detail="The end date is before the start date")


def create(session: Session, data: CreateRecurring) -> Outcome:
    values = stored(data.model_dump(exclude={"today"}))
    if data.freq == "dates" and data.dates:
        values["start_date"] = min(data.dates)
    r = Recurrence(**values)
    check(session, r)
    session.add(r)
    session.flush()
    generate(session, r, data.today)
    return Outcome(r, r.id, {}, state(r))


def update(session: Session, data: UpdateRecurring) -> Outcome:
    r = get_series(session, data.recurrence_id)
    before = state(r)
    changes = stored(data.model_dump(exclude_unset=True, exclude={"recurrence_id", "today"}))
    # which future tasks are still exactly as generated (checked against the old template)
    untouched = [(day, node) for day, row in records(session, r.id).items()
                 if day >= data.today and row.node_id and (node := session.get(Node, row.node_id))
                 and pristine(session, r, node, day)]
    resumed = r.paused and changes.get("paused") is False
    for field, value in changes.items():
        setattr(r, field, value)
    check(session, r)
    if resumed:  # days that passed while paused are not created
        r.generated_until = max(r.generated_until or r.start_date, date.fromordinal(data.today.toordinal() - 1))
    for day, node in untouched:
        node.title, node.parent_id, node.priority = r.title, r.parent_id, r.priority
        node.estimate_minutes, node.due_time, node.notes = r.estimate_minutes, r.due_time, r.notes
        session.add(node)
    session.add(r)
    generate(session, r, data.today)
    after = state(r)
    keys = [k for k in FIELDS if before[k] != after[k]]
    return Outcome(r, r.id, {k: before[k] for k in keys}, {k: after[k] for k in keys})


def day_row(session: Session, r: Recurrence, day: date) -> Optional[Occurrence]:
    row = records(session, r.id).get(day)
    if row is None and not occurs(r, day):
        raise HTTPException(status_code=422, detail="The task does not repeat on that day")
    return row


def add_occurrence(session: Session, data: OneDay) -> Outcome:
    """Makes one day's task now, so that day can be edited or planned on its own."""
    r = get_series(session, data.recurrence_id)
    row = day_row(session, r, data.day)
    if row and row.status == "created":
        raise HTTPException(status_code=409, detail="That day already has its task")
    node = make_task(session, r, data.day, row)
    return Outcome(node, r.id, {}, {"day": data.day.isoformat(), "node_id": node.id})


def skip(session: Session, data: OneDay) -> Outcome:
    r = get_series(session, data.recurrence_id)
    if day_row(session, r, data.day):
        raise HTTPException(status_code=409, detail="That day was already created; delete its task instead")
    row = Occurrence(recurrence_id=r.id, day=data.day, status="skipped")
    session.add(row)
    return Outcome(r, r.id, {}, {"day": data.day.isoformat()})


def delete(session: Session, data: DeleteRecurring) -> Outcome:
    """Stops the series for good. Tasks already created stay."""
    r = get_series(session, data.recurrence_id)
    before = state(r)
    for row in records(session, r.id).values():
        session.delete(row)
    session.flush()
    session.delete(r)
    return Outcome(None, data.recurrence_id, before, {})


def undo_create(session: Session, log):
    r = get_series(session, log.target_id)
    for day, row in records(session, r.id).items():
        node = session.get(Node, row.node_id) if row.node_id else None
        untouched = node is not None and pristine(session, r, node, day)
        session.delete(row)
        session.flush()
        if untouched:
            session.delete(node)
    session.delete(r)


def undo_update(session: Session, log):
    r = get_series(session, log.target_id)
    if any(state(r)[k] != v for k, v in log.after.items()):
        raise HTTPException(status_code=409, detail="The repeating task changed since then")
    for field, value in log.before.items():
        if field in ("start_date", "end_date", "generated_until") and value:
            value = date.fromisoformat(value)
        if field != "generated_until":
            setattr(r, field, value)
    session.add(r)


def undo_skip(session: Session, log):
    row = records(session, log.target_id).get(date.fromisoformat(log.after["day"]))
    if row is None or row.status != "skipped":
        raise HTTPException(status_code=409, detail="That day changed since then")
    session.delete(row)


def no_undo(session: Session, log):
    raise HTTPException(status_code=409, detail="This cannot be undone")


register("create_recurring_task", "Create a task that repeats", CreateRecurring, create, undo_create)
register("update_recurring_task", "Change, pause or end a repeating task (today and later)",
         UpdateRecurring, update, undo_update)
register("add_occurrence", "Create one day of a repeating task early", OneDay, add_occurrence, no_undo)
register("skip_occurrence", "Skip one future day of a repeating task", OneDay, skip, undo_skip)
register("delete_recurring_task", "Delete a repeating task; existing tasks stay",
         DeleteRecurring, delete, no_undo, destructive=True)
