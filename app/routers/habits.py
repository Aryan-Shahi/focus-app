from calendar import monthrange
from collections import Counter
from datetime import date, timedelta
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.database import get_session
from app.models import Habit, HabitGoal, HabitLog, HabitSetting

router = APIRouter(prefix="/api/habits", tags=["habits"])


class HabitIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class LogIn(BaseModel):
    done: bool


class GoalIn(BaseModel):
    target: Optional[int] = Field(ge=1, le=31)  # null removes the goal


class SettingsIn(BaseModel):
    category: Optional[str] = Field(default=None, max_length=30)
    archived: Optional[bool] = None


class MoveIn(BaseModel):
    direction: Literal["up", "down"]


def ordered_habits(session: Session) -> list[tuple[Habit, HabitSetting]]:
    """All habits with their settings: manually ordered ones first, then by creation."""
    saved = {s.habit_id: s for s in session.exec(select(HabitSetting))}
    pairs = [(h, saved.get(h.id) or HabitSetting(habit_id=h.id)) for h in session.exec(select(Habit))]
    return sorted(pairs, key=lambda p: (p[1].position is None, p[1].position or 0, p[0].id))


def streaks(done: set, today: date) -> tuple[int, int]:
    """(current, longest) run of consecutive days, ignoring dates after today."""
    longest = run = 0
    previous = None
    for day in sorted(d for d in done if d <= today):
        run = run + 1 if previous and (day - previous).days == 1 else 1
        longest = max(longest, run)
        previous = day
    alive = previous is not None and (today - previous).days <= 1
    return (run if alive else 0), longest


def percent(part: int, whole: int) -> Optional[float]:
    return round(100 * part / whole, 1) if whole else None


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

    pairs = ordered_habits(session)
    logs = session.exec(
        select(HabitLog).where(HabitLog.log_date >= start, HabitLog.log_date <= end)
    ).all()

    per_day = Counter(log.log_date for log in logs)
    daily = []
    for i in range(days):
        day = start + timedelta(days=i)
        daily.append({"date": day.isoformat(), "count": per_day.get(day, 0)})

    # Streaks and totals use the whole history, not only the days shown.
    history = session.exec(select(HabitLog.log_date).where(HabitLog.log_date <= end)).all()
    current, longest = streaks(set(history), end)

    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "habits": [{"id": h.id, "name": h.name, "category": s.category} for h, s in pairs if not s.archived],
        "archived": [{"id": h.id, "name": h.name} for h, s in pairs if s.archived],
        "logs": [{"habit_id": l.habit_id, "date": l.log_date.isoformat()} for l in logs],
        "daily": daily,
        "stats": {
            "current_streak": current,
            "longest_streak": longest,
            "total_completions": len(history),
            "active_days": len(set(history)),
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


@router.get("/month/{year}/{month}")
def month_view(
    year: int = Path(ge=1970, le=9999),
    month: int = Path(ge=1, le=12),
    today: Optional[date] = None,
    session: Session = Depends(get_session),
):
    """Monthly grid data. Percentages only involve habits that have a goal."""
    today = today or date.today()
    length = monthrange(year, month)[1]
    first, last = date(year, month, 1), date(year, month, length)
    elapsed = min(max((today - first).days + 1, 0), length)

    pairs = ordered_habits(session)
    goals = {g.habit_id: g.target for g in session.exec(select(HabitGoal).where(HabitGoal.month == first))}
    done: dict = {}
    for log in session.exec(select(HabitLog).where(HabitLog.log_date <= max(last, today))):
        done.setdefault(log.habit_id, set()).add(log.log_date)

    rows, daily = [], [0] * length
    for h, s in pairs:
        dates = done.get(h.id, set())
        days = sorted(d.day for d in dates if first <= d <= last)
        # An archived habit stays only where it has history.
        if s.archived and not days and (h.id not in goals or first >= today.replace(day=1)):
            continue
        for d in days:
            daily[d - 1] += 1
        goal, actual = goals.get(h.id), len(days)
        current, longest = streaks(dates, today)
        rows.append({
            "id": h.id, "name": h.name, "category": s.category, "archived": s.archived, "goal": goal, "done_days": days, "actual": actual,
            "remaining": None if goal is None else max(goal - actual, 0),
            "percent": None if goal is None else percent(min(actual, goal), goal),
            # behind = fewer completions than an even pace through the month would give
            "behind": None if goal is None else actual < goal and actual * length < goal * elapsed,
            "current_streak": current, "longest_streak": longest,
        })

    with_goal = [r for r in rows if r["goal"] is not None]
    target = sum(r["goal"] for r in with_goal)
    counted = sum(min(r["actual"], r["goal"]) for r in with_goal)  # extra ticks never exceed a goal
    return {
        "year": year, "month": month, "days": length,
        "first_weekday": first.weekday(),  # 0 = Monday
        "habits": rows, "daily": daily,
        "totals": {
            "habits": len(rows), "habits_with_goal": len(with_goal),
            "target": target, "actual": sum(daily), "remaining": target - counted,
            "progress_percent": percent(counted, target),
            "goals_met": sum(1 for r in with_goal if r["actual"] >= r["goal"]),
            "active_days": sum(1 for c in daily if c),
        },
    }


@router.put("/{habit_id}/goals/{year}/{month}")
def set_goal(
    habit_id: int,
    data: GoalIn,
    year: int = Path(ge=1970, le=9999),
    month: int = Path(ge=1, le=12),
    session: Session = Depends(get_session),
):
    """Sets or removes one month's goal. Other months are never touched."""
    get_habit_or_404(session, habit_id)
    if data.target is not None and data.target > monthrange(year, month)[1]:
        raise HTTPException(status_code=422, detail="Goal is larger than the number of days in that month")
    first = date(year, month, 1)
    goal = session.exec(
        select(HabitGoal).where(HabitGoal.habit_id == habit_id, HabitGoal.month == first)
    ).first()
    if data.target is None:
        if goal:
            session.delete(goal)
    else:
        goal = goal or HabitGoal(habit_id=habit_id, month=first, target=data.target)
        goal.target = data.target
        session.add(goal)
    session.commit()
    return {"habit_id": habit_id, "year": year, "month": month, "target": data.target}


@router.get("/history/{year}/{month}")
def history(
    year: int = Path(ge=1971, le=9999),
    month: int = Path(ge=1, le=12),
    today: Optional[date] = None,
    session: Session = Depends(get_session),
):
    """Completions and goal progress for the 12 months ending with the given month."""
    end = year * 12 + month - 1
    months = [date(i // 12, i % 12 + 1, 1) for i in range(end - 11, end + 1)]
    last = date(year, month, monthrange(year, month)[1])

    done = Counter()  # (habit_id, first day of month) -> completions
    for log in session.exec(
        select(HabitLog).where(HabitLog.log_date >= months[0], HabitLog.log_date <= last)
    ):
        done[(log.habit_id, log.log_date.replace(day=1))] += 1
    goals = session.exec(select(HabitGoal).where(HabitGoal.month >= months[0], HabitGoal.month <= last)).all()

    archived = set(session.exec(select(HabitSetting.habit_id).where(HabitSetting.archived == True)))  # noqa: E712
    current = (today or date.today()).replace(day=1)

    result = []
    for first in months:
        mine = [g for g in goals if g.month == first and not (
            g.habit_id in archived and first >= current and not done[(g.habit_id, first)])]
        target = sum(g.target for g in mine)
        counted = sum(min(done[(g.habit_id, first)], g.target) for g in mine)
        result.append({
            "month": first.isoformat()[:7],
            "completions": sum(n for (_, m), n in done.items() if m == first),
            "target": target,
            "progress_percent": percent(counted, target),
        })
    return result


@router.patch("/{habit_id}/settings")
def update_settings(habit_id: int, data: SettingsIn, session: Session = Depends(get_session)):
    """Changes category and/or archive state. History and goals are kept."""
    get_habit_or_404(session, habit_id)
    row = session.get(HabitSetting, habit_id) or HabitSetting(habit_id=habit_id)
    if data.category is not None:
        row.category = data.category.strip()
    if data.archived is not None:
        row.archived = data.archived
    session.add(row)
    session.commit()
    return {"habit_id": habit_id}


@router.post("/{habit_id}/reorder")
def reorder(habit_id: int, data: MoveIn, session: Session = Depends(get_session)):
    """Swaps a habit with its neighbour among the active habits."""
    get_habit_or_404(session, habit_id)
    rows = [s for _, s in ordered_habits(session) if not s.archived]
    i = next((n for n, s in enumerate(rows) if s.habit_id == habit_id), None)
    if i is None:
        raise HTTPException(status_code=400, detail="Restore the habit before moving it")
    j = i - 1 if data.direction == "up" else i + 1
    if 0 <= j < len(rows):
        rows[i], rows[j] = rows[j], rows[i]
        for position, row in enumerate(rows):
            row.position = position
            session.add(row)
        session.commit()
    return {"habit_id": habit_id}
