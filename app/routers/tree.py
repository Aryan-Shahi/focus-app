from collections import defaultdict

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.database import get_session
from app.models import Node

router = APIRouter(prefix="/api/tree", tags=["tree"])

# Node types that count as checkable "items" in progress bars.
ITEM_TYPES = ("task", "unit")


@router.get("")
def get_tree(session: Session = Depends(get_session)):
    """Returns the whole hierarchy in one call, with roll-up totals and progress.

    For every node:
      - total_seconds: its own time plus the time of everything inside it
      - items_total / items_done / items_left: tasks and units inside it
      - percent_done / percent_left: progress of those items
    """
    nodes = session.exec(select(Node).order_by(Node.position, Node.id)).all()

    children_of = defaultdict(list)
    for node in nodes:
        children_of[node.parent_id].append(node)

    def build(node: Node) -> dict:
        kids = [build(child) for child in children_of.get(node.id, [])]

        items_total = 0
        items_done = 0
        seconds = node.total_seconds  # the node's own time
        for kid in kids:
            seconds += kid["total_seconds"]
            items_total += kid["items_total"]
            items_done += kid["items_done"]
            if kid["node_type"] in ITEM_TYPES:
                items_total += 1
                if kid["is_done"]:
                    items_done += 1

        percent_done = round(100 * items_done / items_total) if items_total else 0
        return {
            "id": node.id,
            "parent_id": node.parent_id,
            "node_type": node.node_type,
            "title": node.title,
            "is_done": node.is_done,
            "position": node.position,
            "priority": node.priority,
            "due_date": node.due_date.isoformat() if node.due_date else None,
            "due_time": node.due_time,
            "estimate_minutes": node.estimate_minutes,
            "notes": node.notes,
            "own_seconds": node.total_seconds,
            "total_seconds": seconds,
            "items_total": items_total,
            "items_done": items_done,
            "items_left": items_total - items_done,
            "percent_done": percent_done,
            "percent_left": (100 - percent_done) if items_total else 0,
            "children": kids,
        }

    return [build(root) for root in children_of.get(None, [])]
