from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Column, DateTime, ForeignKey, Integer
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Node(SQLModel, table=True):
    """Folders, tasks, and syllabus units/subunits all live in this one table.

    node_type is one of: "folder", "task", "unit".
    Deleting a parent deletes its children (ON DELETE CASCADE in the database).
    """

    __tablename__ = "nodes"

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
