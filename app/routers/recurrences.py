"""List repeating tasks and create the ones that are due. Changes go through actions."""
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from app import recurrence
from app.database import get_session
from app.models import Occurrence, Recurrence

router = APIRouter(prefix="/api/recurrences", tags=["recurrences"])


@router.get("")
def list_series(session: Session = Depends(get_session)):
    history = {}
    for row in session.exec(select(Occurrence).order_by(Occurrence.day.desc())):
        history.setdefault(row.recurrence_id, []).append(row)
    return [{**r.model_dump(exclude={"user_id"}),
             "recent": [{"day": o.day, "status": o.status} for o in history.get(r.id, [])[:10]]}
            for r in session.exec(select(Recurrence).order_by(Recurrence.id))]


@router.post("/sync", status_code=204)
def sync(today: date = Query(...), session: Session = Depends(get_session)):
    # the browser's date may differ from the server's by a time zone, not by more
    if abs((today - datetime.now(timezone.utc).date()).days) > 1:
        raise HTTPException(status_code=422, detail="The date on this device looks wrong")
    recurrence.sync(session, today)
