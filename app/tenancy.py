"""Keeps each user's data separate, automatically.

Once `require_user` has set session.info["user_id"], every SELECT on nodes, habits, habit logs
and timer sessions gets an owner filter, and every new row gets its owner filled in. The routers
therefore need no per-query changes, and one user can never read or change another user's rows.
"""
from sqlalchemy import event, select
from sqlalchemy.orm import Session as BaseSession
from sqlalchemy.orm import with_loader_criteria

from app.models import ActionLog, Habit, InboxItem, HabitGoal, HabitLog, HabitSetting, Node, Occurrence, Recurrence, ScheduleBlock, TimerSession


@event.listens_for(BaseSession, "do_orm_execute")
def limit_to_owner(state):
    user_id = state.session.info.get("user_id")
    if user_id is None or not state.is_select or state.is_column_load or state.is_relationship_load:
        return
    my_habits = select(Habit.id).where(Habit.user_id == user_id)
    state.statement = state.statement.options(
        with_loader_criteria(Node, Node.user_id == user_id, include_aliases=True),
        with_loader_criteria(TimerSession, TimerSession.user_id == user_id, include_aliases=True),
        with_loader_criteria(ActionLog, ActionLog.user_id == user_id, include_aliases=True),
        with_loader_criteria(InboxItem, InboxItem.user_id == user_id, include_aliases=True),
        with_loader_criteria(ScheduleBlock, ScheduleBlock.user_id == user_id, include_aliases=True),
        with_loader_criteria(Recurrence, Recurrence.user_id == user_id, include_aliases=True),
        with_loader_criteria(Occurrence, Occurrence.user_id == user_id, include_aliases=True),
        with_loader_criteria(Habit, Habit.user_id == user_id, include_aliases=True),
        with_loader_criteria(HabitLog, HabitLog.habit_id.in_(my_habits), include_aliases=True),
        with_loader_criteria(HabitGoal, HabitGoal.habit_id.in_(my_habits), include_aliases=True),
        with_loader_criteria(HabitSetting, HabitSetting.habit_id.in_(my_habits), include_aliases=True),
    )


@event.listens_for(BaseSession, "before_flush")
def set_owner(session, flush_context, instances):
    user_id = session.info.get("user_id")
    if user_id is None:
        return
    for obj in session.new:
        if isinstance(obj, (Node, Habit, TimerSession, ActionLog, InboxItem, ScheduleBlock, Recurrence, Occurrence)) and obj.user_id is None:
            obj.user_id = user_id
