from collections import Counter
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.database import get_session
from app.models import Habit, HabitLog

router = APIRouter(prefix="/api/habits", tags=["habits"])


class HabitIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class LogIn(BaseModel):
    done: bool


def get_habit_or_404(session: Session, habit_id: int) -> Habit:
    habit = session.get(Habit, habit_id)
    if habit is None:
        raise HTTPException(status_code=404, detail="Habit not found")
    return habit


@router.get("/overview")
def overview(
    end: Optional[date] = None,
    days: int = Query(182, ge=1, le=730),
    session: Session = Depends(get_session),
):
    """Everything the habits page needs in one call.

    `end` should be the user's local "today" (the browser sends it), so the
    server's timezone never decides what day it is.
    """
    end = end or date.today()
    start = end - timedelta(days=days - 1)

    habits = session.exec(select(Habit).order_by(Habit.id)).all()
    logs = session.exec(
        select(HabitLog).where(HabitLog.log_date >= start, HabitLog.log_date <= end)
    ).all()

    per_day = Counter(log.log_date for log in logs)
    daily = []
    for i in range(days):
        day = start + timedelta(days=i)
        daily.append({"date": day.isoformat(), "count": per_day.get(day, 0)})

    # Streaks: consecutive days with at least one habit done.
    longest = run = 0
    for item in daily:
        run = run + 1 if item["count"] > 0 else 0
        longest = max(longest, run)
    index = len(daily) - 1
    if daily[index]["count"] == 0:  # today not done yet doesn't break the streak
        index -= 1
    current = 0
    while index >= 0 and daily[index]["count"] > 0:
        current += 1
        index -= 1

    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "habits": [{"id": h.id, "name": h.name} for h in habits],
        "logs": [{"habit_id": l.habit_id, "date": l.log_date.isoformat()} for l in logs],
        "daily": daily,
        "stats": {
            "current_streak": current,
            "longest_streak": longest,
            "total_completions": len(logs),
            "active_days": sum(1 for d in daily if d["count"] > 0),
            "average_per_day": round(len(logs) / days, 2),
        },
    }


@router.post("", response_model=Habit, status_code=201)
def create_habit(data: HabitIn, session: Session = Depends(get_session)):
    habit = Habit(name=data.name.strip())
    session.add(habit)
    session.commit()
    session.refresh(habit)
    return habit


@router.get("", response_model=list[Habit])
def list_habits(session: Session = Depends(get_session)):
    return session.exec(select(Habit).order_by(Habit.id)).all()


@router.patch("/{habit_id}", response_model=Habit)
def rename_habit(habit_id: int, data: HabitIn, session: Session = Depends(get_session)):
    habit = get_habit_or_404(session, habit_id)
    habit.name = data.name.strip()
    session.add(habit)
    session.commit()
    session.refresh(habit)
    return habit


@router.delete("/{habit_id}", status_code=204)
def delete_habit(habit_id: int, session: Session = Depends(get_session)):
    """Deletes the habit and all its history (ON DELETE CASCADE)."""
    habit = get_habit_or_404(session, habit_id)
    session.delete(habit)
    session.commit()


@router.put("/{habit_id}/logs/{log_date}")
def set_log(habit_id: int, log_date: date, data: LogIn, session: Session = Depends(get_session)):
    """Marks a habit done or not done on one day. Safe to call repeatedly."""
    get_habit_or_404(session, habit_id)
    existing = session.exec(
        select(HabitLog).where(HabitLog.habit_id == habit_id, HabitLog.log_date == log_date)
    ).first()
    if data.done and existing is None:
        session.add(HabitLog(habit_id=habit_id, log_date=log_date))
    elif not data.done and existing is not None:
        session.delete(existing)
    session.commit()
    return {"habit_id": habit_id, "date": log_date.isoformat(), "done": data.done}
