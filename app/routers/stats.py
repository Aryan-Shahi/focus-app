"""Statistics, calculated from finished timer sessions (the source of truth).

The browser sends `tz_offset` (minutes east of UTC, e.g. 345 for Nepal) so days, weeks
and months follow the user's own clock. A session counts on the day it started.
Weeks start on Monday. A timer that is still running is not counted until stopped.
"""
from collections import defaultdict
import re
from datetime import date, datetime, timedelta, timezone
from datetime import time as clock
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.database import get_session
from app.models import Node, TimerSession

router = APIRouter(prefix="/api/stats", tags=["stats"])


def load_rows(session: Session, offset: int, *filters, newest: Optional[int] = None):
    """Finished sessions with their start time converted to the user's local time."""
    rows = []
    query = select(TimerSession).where(TimerSession.ended_at.is_not(None), *filters)
    if newest:  # let the database sort and limit
        query = query.order_by(TimerSession.started_at.desc()).limit(newest)
    for ts in session.exec(query).all():
        started = ts.started_at if ts.started_at.tzinfo else ts.started_at.replace(tzinfo=timezone.utc)
        rows.append((ts, (started + timedelta(minutes=offset)).replace(tzinfo=None)))
    return rows


def today_for(offset: int) -> date:
    return (datetime.now(timezone.utc) + timedelta(minutes=offset)).date()


def week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


def streaks(per_day: dict, end: date):
    longest = run = 0
    prev = None
    for d in sorted(d for d, s in per_day.items() if s > 0):
        run = run + 1 if prev and (d - prev).days == 1 else 1
        longest, prev = max(longest, run), d
    current = 0
    d = end if per_day.get(end, 0) > 0 else end - timedelta(days=1)  # today not started yet keeps the streak
    while per_day.get(d, 0) > 0:
        current += 1
        d -= timedelta(days=1)
    return current, longest


@router.get("/summary")
def summary(
    end: Optional[date] = None,
    tz_offset: int = Query(0, ge=-840, le=840),
    days: int = Query(30, ge=7, le=365),
    session: Session = Depends(get_session),
):
    end = end or today_for(tz_offset)
    rows = load_rows(session, tz_offset)
    per_day, per_week, per_month = defaultdict(int), defaultdict(int), defaultdict(int)
    for ts, local in rows:
        per_day[local.date()] += ts.duration_seconds
        per_week[week_start(local.date())] += ts.duration_seconds
        per_month[(local.year, local.month)] += ts.duration_seconds

    total = sum(per_day.values())
    active = sum(1 for s in per_day.values() if s > 0)
    week_from, month_from = week_start(end), end.replace(day=1)
    current, longest = streaks(per_day, end)

    monthly = []
    for i in range(11, -1, -1):
        year, month = end.year, end.month - i
        while month < 1:
            month, year = month + 12, year - 1
        monthly.append({"month": f"{year}-{month:02d}", "seconds": per_month.get((year, month), 0)})

    return {
        "end": end.isoformat(),
        "totals": {
            "today": per_day.get(end, 0),
            "week": sum(s for d, s in per_day.items() if week_from <= d <= end),
            "month": sum(s for d, s in per_day.items() if month_from <= d <= end),
            "all_time": total,
            "sessions": len(rows),
            "active_days": active,
            "avg_session": round(total / len(rows)) if rows else 0,
            "avg_per_active_day": round(total / active) if active else 0,
            "longest_session": max((ts.duration_seconds for ts, _ in rows), default=0),
            "current_streak": current,
            "longest_streak": longest,
        },
        "daily": [
            {"date": (d := end - timedelta(days=days - 1 - i)).isoformat(), "seconds": per_day.get(d, 0)}
            for i in range(days)
        ],
        "weekly": [
            {"week_start": (w := week_from - timedelta(weeks=i)).isoformat(), "seconds": per_week.get(w, 0)}
            for i in range(11, -1, -1)
        ],
        "monthly": monthly,
    }


@router.get("/breakdown")
def breakdown(
    period: Literal["day", "week", "month", "last7", "last30", "all"] = "week",
    end: Optional[date] = None,
    tz_offset: int = Query(0, ge=-840, le=840),
    session: Session = Depends(get_session),
):
    """Time per folder and task for a period, rolled up through the hierarchy."""
    end = end or today_for(tz_offset)
    start = {
        "day": end, "week": week_start(end), "month": end.replace(day=1),
        "last7": end - timedelta(days=6), "last30": end - timedelta(days=29), "all": None,
    }[period]

    filters = []
    if start is not None:  # only fetch the period: local midnights converted to UTC
        shift = timedelta(minutes=tz_offset)
        first = datetime.combine(start, clock.min, timezone.utc) - shift
        after = datetime.combine(end, clock.min, timezone.utc) + timedelta(days=1) - shift
        filters = [TimerSession.started_at >= first, TimerSession.started_at < after]
    own, count = defaultdict(int), defaultdict(int)
    for ts, _ in load_rows(session, tz_offset, *filters):
        own[ts.node_id] += ts.duration_seconds
        count[ts.node_id] += 1

    children_of = defaultdict(list)
    for node in session.exec(select(Node).order_by(Node.position, Node.id)).all():
        children_of[node.parent_id].append(node)

    def build(node: Node) -> dict:
        kids = [build(c) for c in children_of.get(node.id, [])]
        kids = sorted((k for k in kids if k["seconds"] > 0), key=lambda k: -k["seconds"])
        return {
            "id": node.id,
            "title": node.title,
            "node_type": node.node_type,
            "seconds": own.get(node.id, 0) + sum(k["seconds"] for k in kids),
            "sessions": count.get(node.id, 0) + sum(k["sessions"] for k in kids),
            "children": kids,
        }

    roots = sorted((r for r in map(build, children_of.get(None, [])) if r["seconds"] > 0), key=lambda r: -r["seconds"])
    return {
        "period": period,
        "start": start.isoformat() if start else None,
        "end": end.isoformat(),
        "total_seconds": sum(r["seconds"] for r in roots),
        "sessions": sum(r["sessions"] for r in roots),
        "nodes": roots,
    }


@router.get("/node/{node_id}")
def node_stats(
    node_id: int,
    end: Optional[date] = None,
    tz_offset: int = Query(0, ge=-840, le=840),
    days: int = Query(30, ge=7, le=365),
    session: Session = Depends(get_session),
):
    """Time for one task or folder (including everything inside it) over the last `days` days."""
    node = session.get(Node, node_id)
    if node is None:
        raise HTTPException(status_code=404, detail="Node not found")
    end = end or today_for(tz_offset)

    children_of = defaultdict(list)
    for n in session.exec(select(Node)).all():
        children_of[n.parent_id].append(n.id)
    ids, queue = {node_id}, [node_id]
    while queue:
        for child in children_of.get(queue.pop(), []):
            ids.add(child)
            queue.append(child)

    per_day, durations = defaultdict(int), []
    for ts, local in load_rows(session, tz_offset, TimerSession.node_id.in_(ids)):
        per_day[local.date()] += ts.duration_seconds
        durations.append(ts.duration_seconds)
    total = sum(per_day.values())
    best = max(per_day.items(), key=lambda kv: kv[1], default=None)
    return {
        "id": node.id,
        "title": node.title,
        "total_seconds": total,
        "sessions": len(durations),
        "active_days": sum(1 for s in per_day.values() if s > 0),
        "avg_session": round(total / len(durations)) if durations else 0,
        "best_day": {"date": best[0].isoformat(), "seconds": best[1]} if best else None,
        "daily": [
            {"date": (d := end - timedelta(days=days - 1 - i)).isoformat(), "seconds": per_day.get(d, 0)}
            for i in range(days)
        ],
    }


@router.get("/recent")
def recent_sessions(
    limit: int = Query(20, ge=1, le=200),
    tz_offset: int = Query(0, ge=-840, le=840),
    session: Session = Depends(get_session),
):
    rows = load_rows(session, tz_offset, newest=limit)
    titles = {n.id: n.title for n in session.exec(select(Node)).all()}
    return [
        {
            "id": ts.id,
            "title": titles.get(ts.node_id, "(deleted)"),
            "mode": ts.mode,
            "started_local": local.strftime("%Y-%m-%d %H:%M"),
            "duration_seconds": ts.duration_seconds,
        }
        for ts, local in rows
    ]


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: int, session: Session = Depends(get_session)):
    """Removes a saved session (for example one where you forgot to stop the timer)."""
    ts = session.get(TimerSession, session_id)
    if ts is None:
        raise HTTPException(status_code=404, detail="Session not found")
    if ts.ended_at is None:
        raise HTTPException(status_code=400, detail="That timer is still running. Stop it first.")
    node = session.get(Node, ts.node_id)
    if node is not None:  # keep the stored per-task total in step
        node.total_seconds = max(0, node.total_seconds - ts.duration_seconds)
        session.add(node)
    session.delete(ts)
    session.commit()


@router.post("/recompute")
def recompute_totals(session: Session = Depends(get_session)):
    """Rebuilds each node's stored own-time total from its saved sessions."""
    sums = defaultdict(int)
    for ts, _ in load_rows(session, 0):
        sums[ts.node_id] += ts.duration_seconds
    fixed = 0
    for node in session.exec(select(Node)).all():
        if node.total_seconds != sums.get(node.id, 0):
            node.total_seconds = sums.get(node.id, 0)
            session.add(node)
            fixed += 1
    session.commit()
    return {"fixed": fixed}


class ManualSession(BaseModel):
    node_id: int
    day: date  # the day it happened, in the user's local time
    start: str = "09:00"  # local start time, HH:MM
    minutes: float = Field(gt=0, le=1440)
    tz_offset: int = Field(0, ge=-840, le=840)
    mode: Literal["stopwatch", "pomodoro"] = "stopwatch"


class SessionEdit(BaseModel):
    minutes: float = Field(gt=0, le=1440)


@router.post("/sessions", status_code=201)
def add_session(data: ManualSession, session: Session = Depends(get_session)):
    """Adds a finished session by hand (for work you forgot to track)."""
    node = session.get(Node, data.node_id)
    if node is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if node.node_type not in ("task", "unit"):
        raise HTTPException(status_code=400, detail="Time can only be added to tasks or units")
    match = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", data.start.strip())
    if not match:
        raise HTTPException(status_code=400, detail="Start time must look like 09:30")
    local_start = datetime.combine(data.day, clock(int(match.group(1)), int(match.group(2))))
    started = (local_start - timedelta(minutes=data.tz_offset)).replace(tzinfo=timezone.utc)
    seconds = round(data.minutes * 60)
    ended = started + timedelta(seconds=seconds)
    if ended > datetime.now(timezone.utc) + timedelta(minutes=1):
        raise HTTPException(status_code=400, detail="That session would end in the future")
    ts = TimerSession(node_id=node.id, mode=data.mode, started_at=started, ended_at=ended, duration_seconds=seconds)
    node.total_seconds += seconds
    session.add(ts)
    session.add(node)
    session.commit()
    session.refresh(ts)
    return {"id": ts.id, "duration_seconds": seconds}


@router.patch("/sessions/{session_id}")
def edit_session(session_id: int, data: SessionEdit, session: Session = Depends(get_session)):
    """Changes the length of a finished session (its start time stays the same)."""
    ts = session.get(TimerSession, session_id)
    if ts is None:
        raise HTTPException(status_code=404, detail="Session not found")
    if ts.ended_at is None:
        raise HTTPException(status_code=400, detail="That timer is still running. Stop it first.")
    seconds = round(data.minutes * 60)
    started = ts.started_at if ts.started_at.tzinfo else ts.started_at.replace(tzinfo=timezone.utc)
    node = session.get(Node, ts.node_id)
    if node is not None:
        node.total_seconds = max(0, node.total_seconds + seconds - ts.duration_seconds)
        session.add(node)
    ts.duration_seconds = seconds
    ts.ended_at = started + timedelta(seconds=seconds)
    session.add(ts)
    session.commit()
    return {"id": ts.id, "duration_seconds": seconds}
