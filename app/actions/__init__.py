"""Named, validated operations: the only way the future AI agent will change data.

An action is a Pydantic input schema plus a handler. `run` validates the input, calls the
handler and writes the history row in the same transaction. Ownership comes from the session
(app/tenancy.py), so a handler can only ever reach the logged-in user's rows.
Handlers must not commit.
"""
from dataclasses import dataclass
from typing import Callable, Optional, Type

from fastapi import HTTPException
from pydantic import BaseModel, ValidationError
from sqlmodel import Session

from app.models import ActionLog, utcnow


@dataclass
class Outcome:
    result: BaseModel
    target_id: Optional[int]
    before: dict  # only the fields that changed; empty for a newly created item
    after: dict


@dataclass
class Action:
    name: str
    description: str
    schema: Type[BaseModel]
    handler: Callable
    undo: Callable  # (session, log) -> None; raises 409 if it is no longer safe
    destructive: bool = False  # runs only when the caller passes confirmed=True


ACTIONS: dict[str, Action] = {}


def register(name: str, description: str, schema: Type[BaseModel], handler: Callable, undo: Callable,
             destructive: bool = False):
    ACTIONS[name] = Action(name, description, schema, handler, undo, destructive)


def run(session: Session, name: str, params: dict, source: str = "ui",
        confirmed: bool = False) -> Optional[BaseModel]:
    action = ACTIONS.get(name)
    if action is None:
        raise HTTPException(status_code=404, detail="Unknown action")
    try:
        data = action.schema.model_validate(params)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=[
            {"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()
        ])
    if action.destructive and not confirmed:
        raise HTTPException(status_code=409, detail="This action needs confirmation")
    outcome = action.handler(session, data)
    if outcome.before != outcome.after:  # nothing changed, nothing to remember
        session.add(ActionLog(
            action=name, source=source, target_id=outcome.target_id,
            params=data.model_dump(mode="json", exclude_unset=True),
            before=outcome.before, after=outcome.after,
        ))
    session.commit()
    if outcome.result is not None:  # None after a deletion
        session.refresh(outcome.result)
    return outcome.result


def undo(session: Session, log_id: int) -> None:
    log = session.get(ActionLog, log_id)
    if log is None:
        raise HTTPException(status_code=404, detail="History entry not found")
    if log.undone_at is not None:
        raise HTTPException(status_code=409, detail="Already undone")
    ACTIONS[log.action].undo(session, log)
    log.undone_at = utcnow()
    session.add(log)
    session.commit()


from app.actions import inbox, recurring, schedule, tasks  # noqa: E402,F401  (registers the actions)
