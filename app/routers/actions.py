"""HTTP access to the actions in app/actions, plus their history and undo."""
from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from app import actions
from app.database import get_session
from app.models import ActionLog

router = APIRouter(prefix="/api/actions", tags=["actions"])


@router.get("")
def list_actions():
    """Each action with the JSON schema of its input (what an agent needs to call it)."""
    return [{"name": a.name, "description": a.description, "destructive": a.destructive,
             "input": a.schema.model_json_schema()}
            for a in actions.ACTIONS.values()]


@router.get("/history", response_model=list[ActionLog])
def history(limit: int = Query(50, ge=1, le=200), session: Session = Depends(get_session)):
    return session.exec(select(ActionLog).order_by(ActionLog.id.desc()).limit(limit)).all()


@router.post("/history/{log_id}/undo")
def undo(log_id: int, session: Session = Depends(get_session)):
    actions.undo(session, log_id)
    return {"undone": log_id}


@router.post("/{name}")
def run_action(name: str, params: dict, confirm: bool = False, session: Session = Depends(get_session)):
    # The source is set here, never taken from the request.
    return actions.run(session, name, params, source="ui", confirmed=confirm)
