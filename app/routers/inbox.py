"""Reading the inbox. Changes go through the actions API."""
from typing import Literal

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.database import get_session
from app.models import InboxItem

router = APIRouter(prefix="/api/inbox", tags=["inbox"])


@router.get("", response_model=list[InboxItem])
def list_items(status: Literal["open", "converted", "archived"] = "open",
               session: Session = Depends(get_session)):
    query = select(InboxItem).where(InboxItem.status == status).order_by(InboxItem.id.desc())
    return session.exec(query.limit(500)).all()
