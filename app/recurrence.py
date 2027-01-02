"""Recurring task rules. Occurrences are made when their day arrives, never on completion.

An occurrence row exists for every day that was dealt with, even if its task was later
deleted, so a day is never created twice.
"""
import calendar
from datetime import date, timedelta
from typing import Optional

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.models import Node, Occurrence, Recurrence, ScheduleBlock, TimerSession
from app.routers.nodes import next_position

LOOK_BACK_DAYS = 31  # after a long absence, older days are not recreated


def occurs(r: Recurrence, day: date) -> bool:
    if day < r.start_date or (r.end_date and day > r.end_date):
        return False
    if r.freq == "dates":
        return day.isoformat() in r.dates.split(",")
    if r.freq == "daily":
        return (day - r.start_date).days % r.interval == 0
    if r.freq == "weekly":
        weeks = ((day - timedelta(day.weekday())) - (r.start_date - timedelta(r.start_date.weekday()))).days // 7
        return str(day.weekday()) in r.weekdays.split(",") and weeks % r.interval == 0
    months = (day.year - r.start_date.year) * 12 + day.month - r.start_date.month
    # a start on the 31st falls on the last day of shorter months
    return months % r.interval == 0 and day.day == min(r.start_date.day, calendar.monthrange(day.year, day.month)[1])


def days_between(r: Recurrence, first: date, last: date) -> list[date]:
    return [d for i in range((last - first).days + 1) if occurs(r, d := first + timedelta(i))]


def records(session: Session, recurrence_id: int) -> dict[date, Occurrence]:
    query = select(Occurrence).where(Occurrence.recurrence_id == recurrence_id)
    return {o.day: o for o in session.exec(query)}


def pristine(session: Session, r: Recurrence, node: Node, day: date) -> bool:
    """True if the generated task was never touched, so removing it loses nothing."""
    same = (node.title, node.notes, node.priority, node.estimate_minutes, node.due_date, node.due_time,
            node.parent_id, node.is_done) == (r.title, r.notes, r.priority, r.estimate_minutes, day,
                                              r.due_time, r.parent_id, False)
    return same and not any(session.exec(select(model).where(model.node_id == node.id)).first()
                            for model in (TimerSession, ScheduleBlock))


def make_task(session: Session, r: Recurrence, day: date, row: Optional[Occurrence] = None) -> Node:
    node = Node(node_type="task", title=r.title, parent_id=r.parent_id,
                position=next_position(session, r.parent_id), priority=r.priority,
                estimate_minutes=r.estimate_minutes, notes=r.notes, due_date=day, due_time=r.due_time)
    session.add(node)
    session.flush()
    row = row or Occurrence(recurrence_id=r.id, day=day)
    row.node_id, row.status = node.id, "created"
    session.add(row)
    return node


def generate(session: Session, r: Recurrence, today: date):
    """Creates what is due up to today. Does not commit."""
    if r.paused:
        return
    first = r.generated_until + timedelta(1) if r.generated_until else r.start_date
    first = max(first, today - timedelta(LOOK_BACK_DAYS))
    if first > today:
        return
    done = records(session, r.id)
    due = [d for d in days_between(r, first, today) if d not in done]
    r.generated_until = today
    session.add(r)
    if not due:
        return
    if not r.keep_missed:
        # only the latest day becomes a task; earlier ones are recorded as missed
        for day in due[:-1]:
            session.add(Occurrence(recurrence_id=r.id, day=day, status="missed"))
        for day, row in done.items():
            node = session.get(Node, row.node_id) if row.node_id else None
            if day < due[-1] and node and pristine(session, r, node, day):
                row.node_id, row.status = None, "missed"
                session.add(row)
                session.flush()
                session.delete(node)
        due = due[-1:]
    for day in due:
        make_task(session, r, day)


def sync(session: Session, today: date):
    for recurrence_id in [r.id for r in session.exec(select(Recurrence))]:
        try:
            generate(session, session.get(Recurrence, recurrence_id), today)
            session.commit()
        except IntegrityError:  # another tab made the same day at the same moment
            session.rollback()
