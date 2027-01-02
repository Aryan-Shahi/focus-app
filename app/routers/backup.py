"""Download a backup or CSV file; check and restore a backup. Deliberately not an agent action."""
import json
from typing import Literal

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from app import backup
from app.database import get_session

router = APIRouter(prefix="/api/backup", tags=["backup"])
MAX_BYTES = 10 * 1024 * 1024
CONFIRM_WORD = "REPLACE"


def download(content: str, name: str, media: str) -> Response:
    return Response(content, media_type=media, headers={
        "Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


def read_json(body: bytes) -> dict:
    if len(body) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="That file is larger than 10 MB")
    try:
        return json.loads(body.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        raise HTTPException(status_code=422, detail="Invalid backup: not a JSON file")


@router.get("")
def export_json(session: Session = Depends(get_session)):
    data = backup.export(session)
    name = f"focus-backup-{data['exported_at'][:10]}.json"
    return download(json.dumps(data, ensure_ascii=False), name, "application/json")


@router.get("/csv/{kind}")
def export_csv(kind: Literal["tasks", "sessions", "statistics", "habits", "habit_history", "habit_goals", "inbox", "schedule"],
               tz_offset: int = Query(0, ge=-840, le=840), session: Session = Depends(get_session)):
    # the leading mark makes Excel read the file as UTF-8
    return download("\ufeff" + backup.to_csv(session, kind, tz_offset), f"focus-{kind}.csv",
                    "text/csv; charset=utf-8")


# The file is sent as raw bytes (application/octet-stream), so no upload library is needed.
@router.post("/check")
def check(body: bytes = Body(..., media_type="application/octet-stream")):
    """Validates a file and reports what is in it. Writes nothing."""
    data, _ = backup.parse(read_json(body))
    return backup.summary(data)


@router.post("/restore")
def restore(mode: Literal["add", "replace"] = "add", confirm: str = "",
            body: bytes = Body(..., media_type="application/octet-stream"),
            session: Session = Depends(get_session)):
    if mode == "replace" and confirm != CONFIRM_WORD:
        raise HTTPException(status_code=400, detail=f"Type {CONFIRM_WORD} to confirm replacing your data")
    try:
        return backup.restore(session, read_json(body), mode)
    except SQLAlchemyError as exc:
        session.rollback()
        print(f"Restore failed: {exc}")
        raise HTTPException(status_code=422, detail="Restore failed; nothing was changed")
