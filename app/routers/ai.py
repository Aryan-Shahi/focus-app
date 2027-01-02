import re
from typing import Optional

import openai
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, field_validator
from sqlmodel import Session

from app import credentials
from app.ai import auto
from app.ai import client as ai_client
from app.ai.models import GEMINI_MODELS, MODELS, RECOMMENDED, TASK_ADVICE
from app.ai.schemas import SyllabusNode, SyllabusPlan, TodoPlan
from app.config import settings
from app.database import get_session
from app.models import Node
from app.routers.nodes import get_node_or_404, next_position

router = APIRouter(prefix="/api/ai", tags=["ai"])

MAX_TEXT = 20000
MAX_NODES = 500
MAX_DEPTH = 6

TODO_SYSTEM = (
    "You turn a messy to-do list into a clean, organized plan. "
    "Group related tasks under short group names. Keep the user's own wording, fix typos, "
    "and never invent tasks. If a task clearly has parts, list them as subtasks. "
    "Add milestones only if the text mentions goals or deadlines. "
    "'title' is a short name for the whole list."
)
SYLLABUS_SYSTEM = (
    "You extract the full hierarchical structure of a course syllabus: units, then chapters or "
    "topics, then subtopics, as deeply as the text goes. Keep the original order and wording of "
    "titles. Do not summarize, invent or merge items. Ignore marks, hours and boilerplate unless "
    "they are part of a title. 'subject' is the course name (or 'Syllabus' if unknown)."
)


class PreviewRequest(BaseModel):
    text: str = Field(min_length=3, max_length=MAX_TEXT)
    model: Optional[str] = Field(default=None, max_length=200)

    @field_validator("model")
    @classmethod
    def valid_model(cls, v):
        if v is None or not v.strip():
            return None
        v = v.strip()
        if not re.fullmatch(r"[\w./:@-]+", v):
            raise ValueError("model id contains invalid characters")
        return v


class TodoConfirm(BaseModel):
    plan: TodoPlan
    parent_id: Optional[int] = None


class SyllabusConfirm(BaseModel):
    plan: SyllabusPlan
    parent_id: Optional[int] = None


def default_model(session: Session) -> str:
    rows = credentials.saved(session)
    ready = [p for p in credentials.PROVIDERS
             if (rows.get(p) and rows[p].encrypted_key) or credentials.env_key(p)]
    ready.sort(key=lambda p: not (p in rows and rows[p].is_default))
    provider = ready[0] if ready else "nvidia"
    preferred = rows[provider].model if provider in rows else ""
    return preferred or (GEMINI_MODELS[0]["id"] if provider == "gemini" else settings.default_ai_model)


def run_ai(session: Session, response: Response, kind: str, model: Optional[str], system: str, text: str, schema):
    def call(name: str):
        try:
            key = credentials.user_key(session, auto.provider_of(name))
        except ai_client.AIError as exc:
            exc.kind = "auth"
            raise
        return ai_client.chat_json(name, system, text, schema, api_key=key)

    try:
        model = model or default_model(session)
        if model != auto.AUTO:  # manual choice: exactly that model, no fallback
            plan, used, first, failed = call(model), model, model, []
        else:
            rows = credentials.saved(session)
            ready = [p for p in credentials.PROVIDERS
                     if (p in rows and rows[p].encrypted_key) or credentials.env_key(p)]
            order = auto.candidates(
                kind, text, ready,
                next((p for p, r in rows.items() if r.is_default), ""),
                {p: r.model for p, r in rows.items()},
            )
            plan, used, failed = auto.run(order, call)
            first = order[0]
    except ai_client.AIError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    response.headers["X-AI-Model"] = used
    response.headers["X-AI-Provider"] = auto.provider_of(used)
    response.headers["X-AI-First-Choice"] = first
    response.headers["X-AI-Failed"] = ",".join(m for m, _ in failed)
    return plan


# ---------- models ----------
@router.get("/models")
def list_models(session: Session = Depends(get_session)):
    rows = credentials.saved(session)
    have = {p: bool((rows.get(p) and rows[p].encrypted_key) or credentials.env_key(p)) for p in credentials.PROVIDERS}
    return {
        "configured": any(have.values()),
        "providers": have,
        "gemini_models": GEMINI_MODELS,
        "default": default_model(session),
        "recommended": RECOMMENDED,
        "task_advice": TASK_ADVICE,
        "models": MODELS,
    }


@router.get("/models/live")
def live_models(session: Session = Depends(get_session)):
    """Asks NVIDIA which model ids your key can see."""
    try:
        key = credentials.user_key(session, "nvidia")
        client = ai_client.get_client(key) if key else ai_client.get_client()
        ids = sorted(m.id for m in client.models.list())
    except ai_client.AIError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except openai.OpenAIError:
        raise HTTPException(status_code=502, detail="Could not load the model list from NVIDIA. Check the key.")
    return {"models": ids}


@router.get("/models/live/gemini")
def live_gemini_models(session: Session = Depends(get_session)):
    """Asks Google which Gemini model ids your key can see."""
    try:
        key = credentials.user_key(session, "gemini")
        client = ai_client.get_gemini_client(key) if key else ai_client.get_gemini_client()
        ids = sorted(m.id.removeprefix("models/") for m in client.models.list())
    except ai_client.AIError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except openai.OpenAIError:
        raise HTTPException(status_code=502, detail="Could not load the model list from Gemini. Check the key.")
    return {"models": [i for i in ids if ai_client.is_gemini(i)]}


# ---------- previews (nothing is saved) ----------
@router.post("/todos/preview", response_model=TodoPlan)
def preview_todos(data: PreviewRequest, response: Response, session: Session = Depends(get_session)):
    plan = run_ai(session, response, "todo", data.model, TODO_SYSTEM, data.text, TodoPlan)
    if not plan.groups:
        raise HTTPException(status_code=502, detail="The model found no tasks in that text. Try again or pick another model.")
    return plan


@router.post("/syllabus/preview", response_model=SyllabusPlan)
def preview_syllabus(data: PreviewRequest, response: Response, session: Session = Depends(get_session)):
    plan = run_ai(session, response, "syllabus", data.model, SYLLABUS_SYSTEM, data.text, SyllabusPlan)
    if not plan.units:
        raise HTTPException(status_code=502, detail="The model found no units in that text. Try again or pick another model.")
    return plan


# ---------- confirm (saves what the user approved) ----------
class Builder:
    """Creates nodes with sensible positions. Everything is committed together by the caller."""

    def __init__(self, session: Session):
        self.session = session
        self.next_pos: dict = {}
        self.count = 0

    def add(self, title: str, node_type: str, parent_id: Optional[int]) -> Node:
        if parent_id in self.next_pos:
            pos = self.next_pos[parent_id]
        else:
            pos = next_position(self.session, parent_id)
        self.next_pos[parent_id] = pos + 1
        node = Node(title=title, node_type=node_type, parent_id=parent_id, position=pos)
        self.session.add(node)
        self.session.flush()  # gives the node an id
        self.next_pos[node.id] = 0  # new, so it has no children to look up
        self.count += 1
        return node


def check_destination(session: Session, parent_id: Optional[int]):
    if parent_id is None:
        return
    parent = get_node_or_404(session, parent_id)
    if parent.node_type == "task":
        raise HTTPException(status_code=400, detail="Choose a folder as the destination, not a task")


def count_and_depth(nodes: list[SyllabusNode], depth: int = 1) -> tuple[int, int]:
    total, deepest = 0, depth
    for node in nodes:
        total += 1
        sub_total, sub_depth = count_and_depth(node.children, depth + 1)
        total += sub_total
        deepest = max(deepest, sub_depth if node.children else depth)
    return total, deepest


@router.post("/todos/confirm", status_code=201)
def confirm_todos(data: TodoConfirm, session: Session = Depends(get_session)):
    plan = data.plan
    if not plan.groups:
        raise HTTPException(status_code=400, detail="Nothing to save: the plan has no tasks")
    size = sum(1 + len(t.subtasks) for g in plan.groups for t in g.tasks) + len(plan.milestones)
    if size > MAX_NODES:
        raise HTTPException(status_code=400, detail=f"Too many items (max {MAX_NODES})")
    check_destination(session, data.parent_id)

    b = Builder(session)
    root = b.add(plan.title, "folder", data.parent_id)
    for group in plan.groups:
        container = b.add(group.name, "folder", root.id) if group.name else root
        for task in group.tasks:
            if task.subtasks:  # a task with parts becomes a folder of tasks
                parent = b.add(task.title, "folder", container.id)
                for sub in task.subtasks:
                    b.add(sub, "task", parent.id)
            else:
                b.add(task.title, "task", container.id)
    if plan.milestones:
        milestones = b.add("Milestones", "folder", root.id)
        for m in plan.milestones:
            b.add(m, "unit", milestones.id)
    session.commit()
    return {"root_id": root.id, "created": b.count}


@router.post("/syllabus/confirm", status_code=201)
def confirm_syllabus(data: SyllabusConfirm, session: Session = Depends(get_session)):
    plan = data.plan
    if not plan.units:
        raise HTTPException(status_code=400, detail="Nothing to save: the syllabus has no units")
    total, depth = count_and_depth(plan.units)
    if total > MAX_NODES:
        raise HTTPException(status_code=400, detail=f"Too many items (max {MAX_NODES})")
    if depth > MAX_DEPTH:
        raise HTTPException(status_code=400, detail=f"Too deeply nested (max {MAX_DEPTH} levels)")
    check_destination(session, data.parent_id)

    b = Builder(session)
    root = b.add(plan.subject, "folder", data.parent_id)

    def add_units(nodes: list[SyllabusNode], parent_id: int):
        for node in nodes:  # every unit/subunit becomes a checkable item
            created = b.add(node.title, "unit", parent_id)
            add_units(node.children, created.id)

    add_units(plan.units, root.id)
    session.commit()
    return {"root_id": root.id, "created": b.count}
