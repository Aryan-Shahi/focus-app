"""What is planned and due between two dates. Changes go through the actions API."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from app.database import get_session
from app.models import Node, ScheduleBlock

router = APIRouter(prefix="/api/calendar", tags=["calendar"])


@router.get("")
def calendar(start: date, end: date, today: date = Query(...), session: Session = Depends(get_session)):
    """`today` is the browser's date, so "unscheduled" follows the user's own clock."""
    if not 0 <= (end - start).days <= 62:
        raise HTTPException(status_code=422, detail="Choose a range of up to 62 days")
    nodes = {n.id: n for n in session.exec(select(Node).order_by(Node.position, Node.id))}

    def folder(node):
        parts, parent = [], nodes.get(node.parent_id)
        while parent:
            parts.append(parent.title)
            parent = nodes.get(parent.parent_id)
        return " / ".join(reversed(parts))

    def task(node):
        return {"node_id": node.id, "title": node.title, "folder": folder(node), "is_done": node.is_done,
                "due_date": node.due_date, "due_time": node.due_time, "priority": node.priority,
                "estimate_minutes": node.estimate_minutes}

    blocks = session.exec(select(ScheduleBlock).where(ScheduleBlock.day >= start, ScheduleBlock.day <= end)
                          .order_by(ScheduleBlock.day, ScheduleBlock.start_time, ScheduleBlock.id)).all()
    planned = {b.node_id for b in session.exec(select(ScheduleBlock).where(ScheduleBlock.day >= today))}
    items = [n for n in nodes.values() if n.node_type in ("task", "unit")]
    return {
        "blocks": [{**b.model_dump(exclude={"user_id", "created_at"}),
                    "task": task(nodes[b.node_id]) if b.node_id in nodes else None} for b in blocks],
        "deadlines": [task(n) for n in sorted(items, key=lambda n: n.due_time or "99")
                      if n.due_date and start <= n.due_date <= end],
        "unscheduled": [task(n) for n in items if not n.is_done and n.id not in planned],
    }
