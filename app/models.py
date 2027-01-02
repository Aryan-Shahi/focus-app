from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import JSON, Column, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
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
    priority: int = Field(default=0, sa_column_kwargs={"server_default": "0"})  # 0 none .. 3 high
    # The deadline, in the user's own wall-clock time. Planned working time is stored separately.
    due_date: Optional[date] = Field(default=None, index=True)
    due_time: Optional[str] = Field(default=None, max_length=5)  # "HH:MM", optional
    estimate_minutes: Optional[int] = None
    notes: str = Field(default="", sa_column=Column(Text, nullable=False, server_default=""))
    completed_at: Optional[datetime] = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )  # empty for items completed before Step 41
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


class ActionLog(SQLModel, table=True):
    """What was changed through an action, by whom, and enough to undo it."""

    __tablename__ = "action_log"

    user_id: Optional[int] = owner_column()

    id: Optional[int] = Field(default=None, primary_key=True)
    action: str
    source: str = "ui"  # "ui" now; "agent" in Phase 3
    target_id: Optional[int] = None  # no foreign key: history outlives the item
    params: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    before: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    after: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(
        default_factory=utcnow, sa_column=Column(DateTime(timezone=True), nullable=False)
    )
    undone_at: Optional[datetime] = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )


class SchemaMigration(SQLModel, table=True):
    """Which upgrades in app/migrations.py have run."""

    __tablename__ = "schema_migrations"

    version: int = Field(primary_key=True)
    name: str
    applied_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))


class InboxItem(SQLModel, table=True):
    """Something captured quickly, to be organized later."""

    __tablename__ = "inbox_items"

    user_id: Optional[int] = owner_column()

    id: Optional[int] = Field(default=None, primary_key=True)
    text: str = Field(sa_column=Column(Text, nullable=False))
    kind: str = "note"  # task | idea | reminder | note | remember | plan
    status: str = "open"  # open | converted | archived
    node_id: Optional[int] = Field(  # the task it became
        default=None, sa_column=Column(Integer, ForeignKey("nodes.id", ondelete="SET NULL"), nullable=True)
    )
    created_at: datetime = Field(
        default_factory=utcnow, sa_column=Column(DateTime(timezone=True), nullable=False)
    )


class ScheduleBlock(SQLModel, table=True):
    """Planned time, in the user's own wall-clock time. Never changes a task's deadline."""

    __tablename__ = "schedule_blocks"

    user_id: Optional[int] = owner_column()

    id: Optional[int] = Field(default=None, primary_key=True)
    kind: str = "work"  # work (a planned focus session) | break
    node_id: Optional[int] = Field(
        default=None, sa_column=Column(Integer, ForeignKey("nodes.id", ondelete="CASCADE"), nullable=True)
    )
    title: str = ""  # used when there is no task
    day: date = Field(index=True)
    start_time: str  # "HH:MM"
    end_time: str
    created_at: datetime = Field(
        default_factory=utcnow, sa_column=Column(DateTime(timezone=True), nullable=False)
    )


class Recurrence(SQLModel, table=True):
    """A repeating task: the template and the schedule. Each due day becomes a normal task."""

    __tablename__ = "recurrences"

    user_id: Optional[int] = owner_column()

    id: Optional[int] = Field(default=None, primary_key=True)
    title: str
    parent_id: Optional[int] = Field(
        default=None, sa_column=Column(Integer, ForeignKey("nodes.id", ondelete="SET NULL"), nullable=True)
    )
    priority: int = 0
    estimate_minutes: Optional[int] = None
    due_time: Optional[str] = None
    notes: str = ""
    freq: str  # daily | weekly | monthly | dates
    interval: int = 1
    weekdays: str = ""  # weekly: "0,2,4" (Monday is 0)
    dates: str = ""  # selected dates: "2027-01-05,2027-02-01"
    start_date: date
    end_date: Optional[date] = None
    keep_missed: bool = False
    paused: bool = False
    generated_until: Optional[date] = None  # days up to here have been dealt with
    created_at: datetime = Field(
        default_factory=utcnow, sa_column=Column(DateTime(timezone=True), nullable=False)
    )


class Occurrence(SQLModel, table=True):
    """One dated instance. The unique key is what prevents duplicates."""

    __tablename__ = "recurrence_occurrences"
    __table_args__ = (UniqueConstraint("recurrence_id", "day"),)

    user_id: Optional[int] = owner_column()

    id: Optional[int] = Field(default=None, primary_key=True)
    recurrence_id: int = Field(
        sa_column=Column(Integer, ForeignKey("recurrences.id", ondelete="CASCADE"), nullable=False, index=True)
    )
    day: date
    node_id: Optional[int] = Field(
        default=None, sa_column=Column(Integer, ForeignKey("nodes.id", ondelete="SET NULL"), nullable=True)
    )
    status: str = "created"  # created | missed | skipped
