"""Shapes of the data the AI returns and the user confirms. Pydantic validates all of it."""
from pydantic import BaseModel, Field, model_validator


def clean(text: str) -> str:
    return " ".join(str(text).split())[:200]


class TodoTask(BaseModel):
    title: str
    subtasks: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def tidy(self):
        self.title = clean(self.title)
        self.subtasks = [s for s in (clean(x) for x in self.subtasks) if s]
        return self


class TodoGroup(BaseModel):
    name: str = ""
    tasks: list[TodoTask] = Field(default_factory=list)

    @model_validator(mode="after")
    def tidy(self):
        self.name = clean(self.name)
        self.tasks = [t for t in self.tasks if t.title]
        return self


class TodoPlan(BaseModel):
    title: str = "Todo list"
    groups: list[TodoGroup] = Field(default_factory=list)
    milestones: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def tidy(self):
        self.title = clean(self.title) or "Todo list"
        self.groups = [g for g in self.groups if g.tasks]
        self.milestones = [m for m in (clean(x) for x in self.milestones) if m]
        return self


class SyllabusNode(BaseModel):
    title: str
    children: list["SyllabusNode"] = Field(default_factory=list)

    @model_validator(mode="after")
    def tidy(self):
        self.title = clean(self.title)
        self.children = [c for c in self.children if c.title]
        return self


SyllabusNode.model_rebuild()


class SyllabusPlan(BaseModel):
    subject: str = "Syllabus"
    units: list[SyllabusNode] = Field(default_factory=list)

    @model_validator(mode="after")
    def tidy(self):
        self.subject = clean(self.subject) or "Syllabus"
        self.units = [u for u in self.units if u.title]
        return self
