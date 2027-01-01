from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def owner_column() -> Optional[int]:
    """The user who owns a row. Rows are filtered by it automatically (see app/tenancy.py)."""
    return Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=True),
    )


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(sa_column=Column(String, unique=True, index=True, nullable=False))
    password_hash: str
    created_at: datetime = Field(
        default_factory=utcnow, sa_column=Column(DateTime(timezone=True), nullable=False)
    )


class Node(SQLModel, table=True):
    """Folders, tasks, and syllabus units/subunits all live in this one table.

    node_type is one of: "folder", "task", "unit".
    Deleting a parent deletes its children (ON DELETE CASCADE in the database).
    """

    __tablename__ = "nodes"

    user_id: Optional[int] = owner_column()

    id: Optional[int] = Field(default=None, primary_key=True)
    parent_id: Optional[int] = Field(
        default=None,
        sa_column=Column(
            Integer, ForeignKey("nodes.id", ondelete="CASCADE"), index=True, nullable=True
        ),
    )
    node_type: str = Field(index=True)
    title: str
    is_done: bool = False
    position: int = 0  # order among siblings
    total_seconds: int = 0  # cached roll-up; timer_sessions is the source of truth
    created_at: datetime = Field(
        default_factory=utcnow, sa_column=Column(DateTime(timezone=True), nullable=False)
    )


class TimerSession(SQLModel, table=True):
    """One row per timer run. All statistics are calculated from this table.

    mode is "stopwatch" or "pomodoro".
    ended_at is empty while the timer is still running.
    """

    __tablename__ = "timer_sessions"

    user_id: Optional[int] = owner_column()

    id: Optional[int] = Field(default=None, primary_key=True)
    node_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("nodes.id", ondelete="CASCADE"), index=True, nullable=False
        )
    )
    mode: str
    started_at: datetime = Field(
        default_factory=utcnow, sa_column=Column(DateTime(timezone=True), nullable=False)
    )
    ended_at: Optional[datetime] = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    duration_seconds: int = 0


class Habit(SQLModel, table=True):
    """A habit the user wants to do regularly (e.g. "read 20 minutes")."""

    __tablename__ = "habits"

    user_id: Optional[int] = owner_column()

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    created_at: datetime = Field(
        default_factory=utcnow, sa_column=Column(DateTime(timezone=True), nullable=False)
    )


class HabitLog(SQLModel, table=True):
    """One row means "this habit was done on this day". No row means not done."""

    __tablename__ = "habit_logs"
    __table_args__ = (UniqueConstraint("habit_id", "log_date", name="one_log_per_habit_day"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    habit_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("habits.id", ondelete="CASCADE"), index=True, nullable=False
        )
    )
    log_date: date = Field(sa_column=Column(Date, index=True, nullable=False))


class HabitGoal(SQLModel, table=True):
    """Target completions for one habit in one month. No row means no goal."""

    __tablename__ = "habit_goals"
    __table_args__ = (UniqueConstraint("habit_id", "month", name="one_goal_per_habit_month"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    habit_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("habits.id", ondelete="CASCADE"), index=True, nullable=False
        )
    )
    month: date = Field(sa_column=Column(Date, nullable=False))  # first day of the month
    target: int


class HabitSetting(SQLModel, table=True):
    """Optional category, manual order and archive flag. No row means the defaults."""

    __tablename__ = "habit_settings"

    habit_id: int = Field(
        sa_column=Column(Integer, ForeignKey("habits.id", ondelete="CASCADE"), primary_key=True)
    )
    category: str = ""
    position: Optional[int] = None
    archived: bool = False


class ApiCredential(SQLModel, table=True):
    """One user's saved settings for one AI provider. The key is stored encrypted."""

    __tablename__ = "api_credentials"

    user_id: int = Field(
        sa_column=Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    )
    provider: str = Field(primary_key=True)
    encrypted_key: Optional[str] = None
    model: str = ""
    is_default: bool = False
