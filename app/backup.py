"""Versioned backup and restore of one account's data, plus CSV export.

Never included: passwords, login data, AI keys (encrypted or not) and the undo history.
A restore is validated completely before anything is written, and runs in one transaction.
New owned tables must be added here (tests/test_backup.py fails until they are listed).
"""
import csv
import io
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Literal, Optional

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import delete
from sqlmodel import Session, select

from app import credentials
from app.models import (ActionLog, ApiCredential, Habit, HabitGoal, HabitLog, HabitSetting, InboxItem, Node, Occurrence, Recurrence, ScheduleBlock,
                        TimerSession, utcnow)

FORMAT, VERSION = "focus-app-backup", 1
MAX_ROWS = 100_000
INCLUDED = {"nodes": Node, "timer_sessions": TimerSession, "habits": Habit, "habit_logs": HabitLog,
            "habit_goals": HabitGoal, "habit_settings": HabitSetting, "inbox_items": InboxItem,
            "schedule_blocks": ScheduleBlock,
            "recurrences": Recurrence, "recurrence_occurrences": Occurrence}
EXCLUDED = {"users", "api_credentials", "action_log", "schema_migrations"}


class Row(BaseModel):
    model_config = ConfigDict(extra="ignore")  # user_id and cached totals are never trusted


class NodeRow(Row):
    id: int
    parent_id: Optional[int] = None
    node_type: Literal["folder", "task", "unit"]
    title: str = Field(max_length=500)
    is_done: bool = False
    position: int = 0
    created_at: datetime
    priority: int = Field(0, ge=0, le=3)
    due_date: Optional[date] = None
    due_time: Optional[str] = Field(None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    estimate_minutes: Optional[int] = Field(None, ge=1, le=100000)
    notes: str = Field("", max_length=5000)
    completed_at: Optional[datetime] = None


class SessionRow(Row):
    node_id: int
    mode: Literal["stopwatch", "pomodoro"]
    started_at: datetime
    ended_at: Optional[datetime] = None
    duration_seconds: int = Field(0, ge=0, le=100_000_000)


class HabitRow(Row):
    id: int
    name: str = Field(max_length=200)
    created_at: datetime


class LogRow(Row):
    habit_id: int
    log_date: date


class GoalRow(Row):
    habit_id: int
    month: date
    target: int = Field(ge=1, le=31)


class SettingRow(Row):
    habit_id: int
    category: str = Field("", max_length=30)
    position: Optional[int] = None
    archived: bool = False


class InboxRow(Row):
    text: str = Field(max_length=5000)
    kind: Literal["task", "idea", "reminder", "note", "remember", "plan"] = "note"
    status: Literal["open", "converted", "archived"] = "open"
    node_id: Optional[int] = None
    created_at: datetime


class BlockRow(Row):
    kind: Literal["work", "break"]
    node_id: Optional[int] = None
    title: str = Field("", max_length=200)
    day: date
    start_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    created_at: datetime


class SeriesRow(Row):
    id: int
    title: str = Field(max_length=200)
    parent_id: Optional[int] = None
    priority: int = Field(0, ge=0, le=3)
    estimate_minutes: Optional[int] = Field(None, ge=1, le=100000)
    due_time: Optional[str] = Field(None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    notes: str = Field("", max_length=5000)
    freq: Literal["daily", "weekly", "monthly", "dates"]
    interval: int = Field(1, ge=1, le=365)
    weekdays: str = Field("", pattern=r"^([0-6](,[0-6])*)?$")
    dates: str = Field("", max_length=1200)
    start_date: date
    end_date: Optional[date] = None
    keep_missed: bool = False
    paused: bool = False
    generated_until: Optional[date] = None
    created_at: datetime


class OccurrenceRow(Row):
    recurrence_id: int
    day: date
    node_id: Optional[int] = None
    status: Literal["created", "missed", "skipped"] = "created"


class Preference(Row):
    provider: Literal["nvidia", "gemini"]
    model: str = Field("", max_length=200)
    is_default: bool = False


class Data(Row):
    nodes: list[NodeRow] = Field(max_length=MAX_ROWS)
    timer_sessions: list[SessionRow] = Field(max_length=MAX_ROWS)
    habits: list[HabitRow] = Field(max_length=MAX_ROWS)
    habit_logs: list[LogRow] = Field(max_length=MAX_ROWS)
    habit_goals: list[GoalRow] = Field(default_factory=list, max_length=MAX_ROWS)
    habit_settings: list[SettingRow] = Field(default_factory=list, max_length=MAX_ROWS)
    inbox_items: list[InboxRow] = Field(default_factory=list, max_length=MAX_ROWS)
    schedule_blocks: list[BlockRow] = Field(default_factory=list, max_length=MAX_ROWS)
    recurrences: list[SeriesRow] = Field(default_factory=list, max_length=MAX_ROWS)
    recurrence_occurrences: list[OccurrenceRow] = Field(default_factory=list, max_length=MAX_ROWS)


def utc(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def plain(value):
    if isinstance(value, datetime):
        return utc(value).isoformat()
    return value.isoformat() if isinstance(value, date) else value


def rows_of(session: Session, table: str) -> list[dict]:
    fields = {"nodes": NodeRow, "timer_sessions": SessionRow, "habits": HabitRow, "habit_logs": LogRow,
              "habit_goals": GoalRow, "habit_settings": SettingRow, "inbox_items": InboxRow,
              "schedule_blocks": BlockRow,
              "recurrences": SeriesRow, "recurrence_occurrences": OccurrenceRow}[table].model_fields
    query = select(INCLUDED[table])
    if table == "timer_sessions":
        query = query.where(TimerSession.ended_at.is_not(None))  # a running timer is not history yet
    return [{f: plain(getattr(row, f)) for f in fields} for row in session.exec(query)]


def export(session: Session) -> dict:
    return {
        "format": FORMAT, "version": VERSION, "exported_at": plain(utcnow()),
        "data": {table: rows_of(session, table) for table in INCLUDED},
        "preferences": [{"provider": p, "model": r.model, "is_default": r.is_default}
                        for p, r in credentials.saved(session).items()],
    }


def bad(message: str):
    raise HTTPException(status_code=422, detail="Invalid backup: " + message)


def parse(raw: dict) -> tuple[Data, list[Preference]]:
    """Reads the current format, or a single-account file made by scripts/backup.py."""
    if not isinstance(raw, dict):
        bad("not a backup file")
    if raw.get("format") == FORMAT:
        if raw.get("version") != VERSION:
            bad(f"version {raw.get('version')} is not supported by this app")
        tables, preferences = raw.get("data"), raw.get("preferences", [])
    elif "nodes" in raw and "users" in raw:
        if not isinstance(raw["users"], list) or len(raw["users"]) > 1:
            bad("this script backup holds several accounts")
        tables, preferences = raw, []
    else:
        bad("not a Focus App backup")
    try:
        data = Data.model_validate(tables)
        preferences = [Preference.model_validate(p) for p in preferences]
    except (ValidationError, TypeError) as exc:
        first = exc.errors()[0] if isinstance(exc, ValidationError) else None
        bad(f"{'.'.join(map(str, first['loc']))}: {first['msg']}" if first else "wrong structure")
    check_links(data)
    return data, preferences


def check_links(data: Data):
    nodes = {n.id: n for n in data.nodes}
    habits = {h.id for h in data.habits}
    if len(nodes) != len(data.nodes) or len(habits) != len(data.habits):
        bad("repeated ids")
    for node in data.nodes:
        if node.parent_id is not None and (node.parent_id not in nodes or nodes[node.parent_id].node_type == "task"):
            bad(f"item {node.id} has a missing or impossible parent")
    if len(ordered(data.nodes)) != len(data.nodes):
        bad("folders contain each other in a loop")
    if any(s.node_id not in nodes for s in data.timer_sessions):
        bad("a timer session points to a missing task")
    if any(i.node_id is not None and i.node_id not in nodes for i in data.inbox_items):
        bad("an inbox item points to a missing task")
    if any(b.node_id is not None and b.node_id not in nodes for b in data.schedule_blocks):
        bad("a calendar entry points to a missing task")
    if any(b.end_time <= b.start_time for b in data.schedule_blocks):
        bad("a calendar entry ends before it starts")
    series = {r.id for r in data.recurrences}
    occurrences = [(o.recurrence_id, o.day) for o in data.recurrence_occurrences]
    if len(series) != len(data.recurrences) or len(occurrences) != len(set(occurrences)):
        bad("repeated repeating-task records")
    if any(o.recurrence_id not in series or (o.node_id is not None and o.node_id not in nodes)
           for o in data.recurrence_occurrences):
        bad("repeating-task history points to something missing")
    if any(r.parent_id is not None and (r.parent_id not in nodes or nodes[r.parent_id].node_type == "task")
           for r in data.recurrences):
        bad("a repeating task has a missing or impossible folder")
    for rows in (data.habit_logs, data.habit_goals, data.habit_settings):
        if any(r.habit_id not in habits for r in rows):
            bad("habit history points to a missing habit")
    for keys in ([(r.habit_id, r.log_date) for r in data.habit_logs],
                 [(r.habit_id, r.month) for r in data.habit_goals],
                 [r.habit_id for r in data.habit_settings]):
        if len(keys) != len(set(keys)):
            bad("repeated habit records")


def ordered(nodes: list) -> list:
    """Parents before children. Items caught in a loop are left out."""
    children = defaultdict(list)
    for node in nodes:
        children[node.parent_id].append(node)
    result, queue = [], list(children[None])
    while queue:
        node = queue.pop()
        result.append(node)
        queue.extend(children[node.id])
    return result


def summary(data: Data) -> dict:
    counts = {table: len(getattr(data, table)) for table in INCLUDED}
    counts["unfinished_timers_skipped"] = sum(s.ended_at is None for s in data.timer_sessions)
    return counts


def erase(session: Session, inbox: bool):
    """Deletes the logged-in user's backed-up data. Every statement names the owner itself."""
    uid = session.info["user_id"]
    if session.exec(select(TimerSession).where(TimerSession.ended_at.is_(None))).first():
        raise HTTPException(status_code=409, detail="Stop the running timer before replacing your data")
    mine = select(Habit.id).where(Habit.user_id == uid)
    if inbox:  # a file made before the inbox existed leaves the inbox alone
        session.execute(delete(InboxItem).where(InboxItem.user_id == uid)
                        .execution_options(synchronize_session=False))
    for statement in (
        delete(ScheduleBlock).where(ScheduleBlock.user_id == uid),
        delete(Occurrence).where(Occurrence.user_id == uid),
        delete(Recurrence).where(Recurrence.user_id == uid),
        delete(TimerSession).where(TimerSession.user_id == uid),
        delete(HabitLog).where(HabitLog.habit_id.in_(mine)),
        delete(HabitGoal).where(HabitGoal.habit_id.in_(mine)),
        delete(HabitSetting).where(HabitSetting.habit_id.in_(mine)),
        delete(Habit).where(Habit.user_id == uid),
        delete(ActionLog).where(ActionLog.user_id == uid),  # its item ids no longer apply
        delete(Node).where(Node.user_id == uid),
    ):
        session.execute(statement.execution_options(synchronize_session=False))
    session.expire_all()


def restore(session: Session, raw: dict, mode: str) -> dict:
    """mode "add": imports copies next to what exists. mode "replace": erases first."""
    data, preferences = parse(raw)
    if mode == "replace":
        erase(session, inbox="inbox_items" in raw.get("data", {}))

    parent = None
    position = None
    if mode == "add" and data.nodes:
        roots = session.exec(select(Node).where(Node.parent_id == None)).all()  # noqa: E711
        folder = Node(node_type="folder", title=f"Restored {date.today().isoformat()}",
                      position=max((n.position for n in roots), default=-1) + 1)
        session.add(folder)
        session.flush()
        parent, position = folder.id, 0

    seconds = defaultdict(int)
    for s in data.timer_sessions:
        if s.ended_at is not None:
            seconds[s.node_id] += s.duration_seconds
    new_ids = {}
    for old in ordered(data.nodes):
        fields = old.model_dump(exclude={"id", "parent_id"})
        fields["created_at"], fields["completed_at"] = utc(old.created_at), utc(old.completed_at)
        node = Node(**fields, total_seconds=seconds[old.id],
                    parent_id=new_ids[old.parent_id] if old.parent_id is not None else parent)
        session.add(node)
        session.flush()
        new_ids[old.id] = node.id
    for s in data.timer_sessions:
        if s.ended_at is not None:
            session.add(TimerSession(node_id=new_ids[s.node_id], mode=s.mode, started_at=utc(s.started_at),
                                     ended_at=utc(s.ended_at), duration_seconds=s.duration_seconds))

    taken = {h.name for h in session.exec(select(Habit))}
    habit_ids = {}
    for old in sorted(data.habits, key=lambda h: h.id):
        name = old.name + " (restored)" if old.name in taken else old.name
        habit = Habit(name=name, created_at=utc(old.created_at))
        session.add(habit)
        session.flush()
        habit_ids[old.id] = habit.id
    for rows, model in ((data.habit_logs, HabitLog), (data.habit_goals, HabitGoal),
                        (data.habit_settings, HabitSetting)):
        for row in rows:
            session.add(model(**{**row.model_dump(), "habit_id": habit_ids[row.habit_id]}))

    for row in data.inbox_items:
        session.add(InboxItem(text=row.text, kind=row.kind, status=row.status,
                              node_id=new_ids.get(row.node_id), created_at=utc(row.created_at)))

    for row in data.schedule_blocks:
        session.add(ScheduleBlock(**row.model_dump(exclude={"node_id", "created_at"}),
                                  node_id=new_ids.get(row.node_id), created_at=utc(row.created_at)))

    series_ids = {}
    for row in data.recurrences:
        fields = row.model_dump(exclude={"id", "parent_id", "created_at"})
        if mode == "add":
            fields["paused"] = True  # otherwise the copy and the original would both repeat
        series = Recurrence(**fields, parent_id=new_ids.get(row.parent_id, parent), created_at=utc(row.created_at))
        session.add(series)
        session.flush()
        series_ids[row.id] = series.id
    for row in data.recurrence_occurrences:
        session.add(Occurrence(recurrence_id=series_ids[row.recurrence_id], day=row.day,
                               node_id=new_ids.get(row.node_id), status=row.status))

    have = credentials.saved(session)  # existing settings and keys are never overwritten
    has_default = any(r.is_default for r in have.values())
    for p in preferences:
        if p.provider not in have:
            session.add(ApiCredential(user_id=session.info["user_id"], provider=p.provider, model=p.model,
                                      is_default=p.is_default and not has_default))
            has_default = has_default or p.is_default
    session.commit()
    return summary(data)


# ---------- CSV (for spreadsheets; JSON is the format that restores) ----------
CSV_KINDS = ("tasks", "sessions", "statistics", "habits", "habit_history", "habit_goals", "inbox", "schedule")


def safe(value):
    """Stops a spreadsheet from running text that looks like a formula."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return "" if value is None else value


def to_csv(session: Session, kind: str, tz_offset: int) -> str:
    nodes = {n.id: n for n in session.exec(select(Node).order_by(Node.position, Node.id))}
    habits = {h.id: h for h in session.exec(select(Habit).order_by(Habit.id))}
    shift = timedelta(minutes=tz_offset)

    def path(node_id):
        parts = []
        while node_id in nodes:
            parts.append(nodes[node_id].title)
            node_id = nodes[node_id].parent_id
        return " / ".join(reversed(parts))

    def local(value):
        return (utc(value) + shift).strftime("%Y-%m-%d %H:%M") if value else None

    def sessions():
        return session.exec(select(TimerSession).where(TimerSession.ended_at.is_not(None))
                            .order_by(TimerSession.started_at))

    if kind == "tasks":  # folders are included, with their type
        header = ["path", "type", "done", "completed", "priority", "deadline_date", "deadline_time",
                  "estimate_minutes", "tracked_seconds", "notes"]
        rows = [[path(n.id), n.node_type, n.is_done, local(n.completed_at), n.priority, n.due_date,
                 n.due_time, n.estimate_minutes, n.total_seconds, n.notes] for n in nodes.values()]
    elif kind == "sessions":
        header = ["task", "mode", "started", "ended", "seconds"]
        rows = [[path(s.node_id), s.mode, local(s.started_at), local(s.ended_at), s.duration_seconds]
                for s in sessions()]
    elif kind == "statistics":
        header = ["date", "task", "sessions", "seconds"]
        totals = defaultdict(lambda: [0, 0])
        for s in sessions():
            entry = totals[(local(s.started_at)[:10], path(s.node_id))]
            entry[0] += 1
            entry[1] += s.duration_seconds
        rows = [[*key, *value] for key, value in sorted(totals.items())]
    elif kind == "inbox":
        header = ["created", "kind", "status", "text"]
        rows = [[local(i.created_at), i.kind, i.status, i.text]
                for i in session.exec(select(InboxItem).order_by(InboxItem.id))]
    elif kind == "schedule":
        header = ["date", "start", "end", "type", "task_or_title"]
        rows = [[b.day, b.start_time, b.end_time, b.kind, path(b.node_id) if b.node_id else b.title]
                for b in session.exec(select(ScheduleBlock).order_by(ScheduleBlock.day, ScheduleBlock.start_time))]
    elif kind == "habits":
        header = ["habit", "category", "archived", "created"]
        saved = {s.habit_id: s for s in session.exec(select(HabitSetting))}
        rows = [[h.name, s.category if (s := saved.get(h.id)) else "", bool(s and s.archived),
                 local(h.created_at)] for h in habits.values()]
    elif kind == "habit_history":
        header = ["date", "habit"]
        rows = [[log.log_date, habits[log.habit_id].name]
                for log in session.exec(select(HabitLog).order_by(HabitLog.log_date, HabitLog.habit_id))]
    else:
        header = ["month", "habit", "target"]
        rows = [[g.month.strftime("%Y-%m"), habits[g.habit_id].name, g.target]
                for g in session.exec(select(HabitGoal).order_by(HabitGoal.month, HabitGoal.habit_id))]

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(header)
    writer.writerows([safe(v) for v in row] for row in rows)
    return out.getvalue()
