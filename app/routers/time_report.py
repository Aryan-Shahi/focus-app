"""Estimated vs actual time.

"Actual" is the sum of finished timer sessions (the source of truth) on an item and everything
inside it. Timers have no pause: stopping ends a session, so idle time between sessions is not
counted, and the one-running-timer rule prevents overlapping timers. A running timer is
reported separately.
"""
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from statistics import median

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from app.database import get_session
from app.models import Node, TimerSession
from app.routers.nodes import get_node_or_404

router = APIRouter(prefix="/api/time", tags=["time"])
ITEM_TYPES = ("task", "unit")
COMMON_WORDS = {"the", "and", "for", "with", "from", "into", "about"}
SIMILAR_AT = 0.3  # share of title words two tasks must have in common


def aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def load(session: Session):
    nodes = {n.id: n for n in session.exec(select(Node))}
    children = defaultdict(list)
    for node in nodes.values():
        children[node.parent_id].append(node.id)
    finished, running = defaultdict(list), []
    for ts in session.exec(select(TimerSession)):
        if ts.ended_at is None:
            running.append(ts)
        else:
            finished[ts.node_id].append(ts)
    return nodes, children, finished, running


def inside(node_id: int, children) -> list[int]:
    ids, queue = [], [node_id]
    while queue:
        current = queue.pop()
        ids.append(current)
        queue.extend(children.get(current, []))
    return ids


def seconds_of(node_id: int, children, finished) -> int:
    return sum(ts.duration_seconds for i in inside(node_id, children) for ts in finished.get(i, []))


def words(title: str) -> set[str]:
    return {w for w in re.findall(r"[^\W\d_]{3,}", title.lower())} - COMMON_WORDS


def compare(estimate_minutes, actual: int, done: bool) -> dict:
    """Difference is actual minus estimate. An unfinished item is never called "under"."""
    if not estimate_minutes or not actual:
        return {"difference_seconds": None, "percent": None, "state": None}
    estimate = estimate_minutes * 60
    difference = actual - estimate
    state = "over" if difference > 0 else ("in_progress" if not done else "under" if difference < 0 else "exact")
    return {"difference_seconds": difference, "percent": round(100 * difference / estimate), "state": state}


def similar_to(node: Node, nodes, children, finished) -> dict:
    """Finished, timed items with alike titles; if there are none, others in the same folder."""
    mine = words(node.title)
    candidates = [n for n in nodes.values() if n.id != node.id and n.node_type in ITEM_TYPES and n.is_done]
    timed = [(n, seconds_of(n.id, children, finished)) for n in candidates]
    timed = [(n, s) for n, s in timed if s > 0]

    def score(other):
        theirs = words(other.title)
        return len(mine & theirs) / len(mine | theirs) if mine and theirs else 0

    matches, basis = [(n, s) for n, s in timed if score(n) >= SIMILAR_AT], "similar titles"
    if matches:
        matches.sort(key=lambda m: score(m[0]), reverse=True)
    elif node.parent_id is not None:
        matches, basis = [(n, s) for n, s in timed if n.parent_id == node.parent_id], "same folder"
    return {
        "basis": basis if matches else None,
        "count": len(matches),
        "average_seconds": round(sum(s for _, s in matches) / len(matches)) if matches else None,
        "examples": [{"title": n.title, "actual_seconds": s, "estimate_minutes": n.estimate_minutes}
                     for n, s in matches[:5]],
    }


@router.get("/tasks/{node_id}")
def task_report(node_id: int, tz_offset: int = Query(0, ge=-840, le=840),
                session: Session = Depends(get_session)):
    node = get_node_or_404(session, node_id)
    nodes, children, finished, running = load(session)
    ids = set(inside(node_id, children))
    sessions = [ts for i in ids for ts in finished.get(i, [])]
    actual = sum(ts.duration_seconds for ts in sessions)
    per_day = defaultdict(int)
    for ts in sessions:
        per_day[(aware(ts.started_at) + timedelta(minutes=tz_offset)).date()] += ts.duration_seconds
    now = datetime.now(timezone.utc)
    return {
        "estimate_minutes": node.estimate_minutes,
        "actual_seconds": actual,
        "running_seconds": sum(max(0, int((now - aware(ts.started_at)).total_seconds()))
                               for ts in running if ts.node_id in ids),
        **compare(node.estimate_minutes, actual, node.is_done),
        "session_count": len(sessions),
        "history": [{"date": d.isoformat(), "seconds": s} for d, s in sorted(per_day.items(), reverse=True)[:14]],
        "similar": similar_to(node, nodes, children, finished),
    }


@router.get("/overview")
def overview(limit: int = Query(30, ge=1, le=200), session: Session = Depends(get_session)):
    """Finished items that had both an estimate and tracked time."""
    nodes, children, finished, _ = load(session)
    rows = []
    for node in nodes.values():
        if node.node_type not in ITEM_TYPES or not node.is_done or not node.estimate_minutes:
            continue
        actual = seconds_of(node.id, children, finished)
        if actual:
            rows.append((node, actual))
    # newest first; items completed before completion times were recorded go last
    rows.sort(key=lambda r: (aware(r[0].completed_at).timestamp() if r[0].completed_at else 0, r[0].id),
              reverse=True)
    ratios = [actual / (n.estimate_minutes * 60) for n, actual in rows]
    return {
        "count": len(rows),
        "median_ratio": round(median(ratios), 2) if ratios else None,
        "items": [{"id": n.id, "title": n.title, "estimate_minutes": n.estimate_minutes,
                   "actual_seconds": actual, **compare(n.estimate_minutes, actual, True)}
                  for n, actual in rows[:limit]],
    }
