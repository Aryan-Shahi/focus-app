from collections import defaultdict
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.database import get_session
from app.models import Node

router = APIRouter(prefix="/api/nodes", tags=["nodes"])


class NodeCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    node_type: Literal["folder", "task", "unit"]
    parent_id: Optional[int] = None


class NodeUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    is_done: Optional[bool] = None


class NodeTarget(BaseModel):
    parent_id: Optional[int] = None  # null means the top level


def get_node_or_404(session: Session, node_id: int) -> Node:
    node = session.get(Node, node_id)
    if node is None:
        raise HTTPException(status_code=404, detail="Node not found")
    return node


def next_position(session: Session, parent_id: Optional[int]) -> int:
    siblings = session.exec(select(Node).where(Node.parent_id == parent_id)).all()
    return max((n.position for n in siblings), default=-1) + 1


def check_destination(session: Session, node: Node, parent_id: Optional[int]) -> None:
    """Raises an error if `node` may not be placed inside `parent_id`."""
    if parent_id is None:
        return
    parent = get_node_or_404(session, parent_id)
    if parent.node_type == "task":
        raise HTTPException(status_code=400, detail="A task cannot contain other items")
    # Walk up from the destination: if we meet `node`, the destination is inside it.
    current: Optional[Node] = parent
    while current is not None:
        if current.id == node.id:
            raise HTTPException(status_code=400, detail="Cannot place an item inside itself")
        current = session.get(Node, current.parent_id) if current.parent_id else None


def copy_subtree(session: Session, source: Node, parent_id: Optional[int], title: str) -> Node:
    """Copies a node and everything inside it. Progress, time and deadlines are not copied."""
    position = next_position(session, parent_id)
    # Read the whole tree once, before adding anything, instead of once per folder.
    children_of = defaultdict(list)
    for node in session.exec(select(Node).order_by(Node.position, Node.id)).all():
        children_of[node.parent_id].append(node)

    def copy(node: Node, parent_id: Optional[int], title: str, position: int) -> Node:
        new_node = Node(title=title, node_type=node.node_type, parent_id=parent_id, position=position,
                        priority=node.priority, estimate_minutes=node.estimate_minutes, notes=node.notes)
        session.add(new_node)
        session.flush()  # gives new_node an id
        for index, child in enumerate(children_of.get(node.id, [])):
            copy(child, new_node.id, child.title, index)
        return new_node

    return copy(source, parent_id, title, position)


@router.post("", response_model=Node, status_code=201)
def create_node(data: NodeCreate, session: Session = Depends(get_session)):
    from app import actions

    if data.node_type == "task" and data.title.strip():  # recorded in the action history
        return actions.run(session, "create_task", {"title": data.title, "parent_id": data.parent_id})
    if data.parent_id is not None:
        parent = get_node_or_404(session, data.parent_id)
        if parent.node_type == "task":
            raise HTTPException(status_code=400, detail="A task cannot contain other items")

    node = Node(
        title=data.title,
        node_type=data.node_type,
        parent_id=data.parent_id,
        position=next_position(session, data.parent_id),
    )
    session.add(node)
    session.commit()
    session.refresh(node)
    return node


@router.get("", response_model=list[Node])
def list_children(parent_id: Optional[int] = None, session: Session = Depends(get_session)):
    """Lists the direct children of parent_id. Leave it out to list the top level."""
    query = select(Node).where(Node.parent_id == parent_id).order_by(Node.position, Node.id)
    return session.exec(query).all()


@router.get("/{node_id}", response_model=Node)
def get_node(node_id: int, session: Session = Depends(get_session)):
    return get_node_or_404(session, node_id)


@router.patch("/{node_id}", response_model=Node)
def update_node(node_id: int, data: NodeUpdate, session: Session = Depends(get_session)):
    node = get_node_or_404(session, node_id)
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    from app import actions

    if node.node_type in ("task", "unit"):  # through actions: history and completion time
        if changes.get("title", "").strip():
            actions.run(session, "update_task", {"task_id": node.id, "title": changes.pop("title")})
        if changes.get("is_done") is not None:
            actions.run(session, "complete_task", {"task_id": node.id, "done": changes.pop("is_done")})
    for field, value in changes.items():
        setattr(node, field, value)
    session.add(node)
    session.commit()
    session.refresh(node)
    return node


@router.post("/{node_id}/move", response_model=Node)
def move_node(node_id: int, target: NodeTarget, session: Session = Depends(get_session)):
    """Moves a node (with everything inside it) into another folder or the top level."""
    node = get_node_or_404(session, node_id)
    check_destination(session, node, target.parent_id)
    if node.parent_id != target.parent_id:
        node.parent_id = target.parent_id
        node.position = next_position(session, target.parent_id)
        session.add(node)
        session.commit()
        session.refresh(node)
    return node


@router.post("/{node_id}/copy", response_model=Node, status_code=201)
def copy_node(node_id: int, target: NodeTarget, session: Session = Depends(get_session)):
    """Copies a node (with everything inside it). Copies start unchecked with no time."""
    node = get_node_or_404(session, node_id)
    check_destination(session, node, target.parent_id)
    title = node.title + " (copy)" if node.parent_id == target.parent_id else node.title
    new_node = copy_subtree(session, node, target.parent_id, title)
    session.commit()
    session.refresh(new_node)
    return new_node


@router.delete("/{node_id}", status_code=204)
def delete_node(node_id: int, session: Session = Depends(get_session)):
    """Deletes the node. Its children are deleted by the database (ON DELETE CASCADE)."""
    node = get_node_or_404(session, node_id)
    session.delete(node)
    session.commit()


class Reorder(BaseModel):
    direction: Literal["up", "down"]


@router.post("/{node_id}/reorder")
def reorder_node(node_id: int, data: Reorder, session: Session = Depends(get_session)):
    """Moves a node one place up or down among its siblings."""
    node = get_node_or_404(session, node_id)
    siblings = session.exec(
        select(Node).where(Node.parent_id == node.parent_id).order_by(Node.position, Node.id)
    ).all()
    i = next(k for k, n in enumerate(siblings) if n.id == node.id)
    j = i - 1 if data.direction == "up" else i + 1
    moved = 0 <= j < len(siblings)
    if moved:
        siblings[i], siblings[j] = siblings[j], siblings[i]
    for position, sibling in enumerate(siblings):  # renumber so positions are always 0..n-1
        sibling.position = position
        session.add(sibling)
    session.commit()
    return {"moved": moved}
