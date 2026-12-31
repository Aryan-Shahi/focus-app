from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.database import get_session
from app.models import Node, TimerSession

router = APIRouter(prefix="/api/timers", tags=["timers"])


class TimerStop(BaseModel):
    # Used by Pomodoro: the session never records more than the planned focus time.
    cap_seconds: Optional[int] = Field(default=None, ge=1)


class TimerStart(BaseModel):
    node_id: int
    mode: Literal["stopwatch", "pomodoro"] = "stopwatch"


def get_running(session: Session) -> Optional[TimerSession]:
    query = select(TimerSession).where(TimerSession.ended_at == None)  # noqa: E711
    return session.exec(query).first()


@router.post("/start", response_model=TimerSession, status_code=201)
def start_timer(data: TimerStart, session: Session = Depends(get_session)):
    node = session.get(Node, data.node_id)
    if node is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if node.node_type not in ("task", "unit"):
        raise HTTPException(status_code=400, detail="Timers can only run on tasks or units")

    if get_running(session) is not None:
        raise HTTPException(status_code=409, detail="A timer is already running. Stop it first.")

    timer = TimerSession(node_id=data.node_id, mode=data.mode)
    session.add(timer)
    try:
        session.commit()
    except IntegrityError:
        # Two requests raced; the database's one-running-timer rule caught it.
        session.rollback()
        raise HTTPException(status_code=409, detail="A timer is already running. Stop it first.")
    session.refresh(timer)
    return timer


@router.post("/stop", response_model=TimerSession)
def stop_timer(data: Optional[TimerStop] = None, session: Session = Depends(get_session)):
    timer = get_running(session)
    if timer is None:
        raise HTTPException(status_code=404, detail="No timer is running")

    # Duration is calculated on the server from its own clock.
    now = datetime.now(timezone.utc)
    started = timer.started_at
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    seconds = max(0, int((now - started).total_seconds()))

    if data is not None and data.cap_seconds is not None and seconds > data.cap_seconds:
        seconds = data.cap_seconds
        now = started + timedelta(seconds=seconds)

    timer.ended_at = now
    timer.duration_seconds = seconds

    node = session.get(Node, timer.node_id)
    if node is not None:
        node.total_seconds += seconds  # this task's own cached total
        session.add(node)

    session.add(timer)
    session.commit()
    session.refresh(timer)
    return timer


@router.get("/current", response_model=Optional[TimerSession])
def current_timer(session: Session = Depends(get_session)):
    """Returns the running timer, or null if none is running."""
    return get_running(session)


@router.get("", response_model=list[TimerSession])
def list_sessions(node_id: Optional[int] = None, session: Session = Depends(get_session)):
    """Lists saved timer sessions, newest first. Add ?node_id=5 to filter by task."""
    query = select(TimerSession).order_by(TimerSession.started_at.desc())
    if node_id is not None:
        query = query.where(TimerSession.node_id == node_id)
    return session.exec(query).all()
