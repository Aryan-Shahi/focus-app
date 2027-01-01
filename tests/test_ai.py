import json

import httpx
import openai
import pytest

import app.ai.client as ac
from app.ai.schemas import TodoPlan

GOOD = json.dumps({"title": "Week", "groups": [{"name": "Uni", "tasks": [{"title": " Read  ch1 ", "subtasks": ["a", " ", "b"]}, {"title": ""}]}], "milestones": ["Exam"]})
SYLLABUS = json.dumps({"subject": "OS", "units": [{"title": "U1", "children": [{"title": "1.1"}]}, {"title": "U2"}]})


class Reply:
    def __init__(self, text):
        self.choices = [type("C", (), {"message": type("M", (), {"content": text})()})()]


class FakeClient:
    def __init__(self, script):
        self.script, self.calls = list(script), []
        self.chat = type("Chat", (), {"completions": self})()

    def create(self, **kwargs):
        self.calls.append(kwargs)
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return Reply(item)


def api_error(cls, code):
    return cls("boom", response=httpx.Response(code, request=httpx.Request("POST", "http://x")), body=None)


def use(monkeypatch, script):
    fake = FakeClient(script)
    monkeypatch.setattr(ac, "get_client", lambda: fake)
    return fake


def test_guided_json_fallback_fences_and_cleanup(monkeypatch):
    fake = use(monkeypatch, [api_error(openai.BadRequestError, 400), "<think>hmm</think>```json\n" + GOOD + "\n```"])
    plan = ac.chat_json("m", "sys", "text", TodoPlan)
    assert "extra_body" in fake.calls[0] and "extra_body" not in fake.calls[1]
    assert [t.title for t in plan.groups[0].tasks] == ["Read ch1"] and plan.groups[0].tasks[0].subtasks == ["a", "b"]


def test_retry_then_give_up(monkeypatch):
    fake = use(monkeypatch, ["not json", GOOD])
    assert ac.chat_json("m", "s", "t", TodoPlan).groups and len(fake.calls) == 2
    use(monkeypatch, ["x", "y", "z"])
    with pytest.raises(ac.AIError) as e:
        ac.chat_json("m", "s", "t", TodoPlan)
    assert e.value.status_code == 502


@pytest.mark.parametrize("cls,code,expected", [(openai.AuthenticationError, 401, 502), (openai.RateLimitError, 429, 429), (openai.NotFoundError, 404, 400)])
def test_error_mapping(monkeypatch, cls, code, expected):
    use(monkeypatch, [api_error(cls, code)])
    with pytest.raises(ac.AIError) as e:
        ac.chat_json("m", "s", "t", TodoPlan)
    assert e.value.status_code == expected


def test_no_api_key_is_a_clear_503(alice):
    r = alice.post("/api/ai/todos/preview", json={"text": "buy milk"})
    assert r.status_code == 503 and "NVIDIA_API_KEY" in r.json()["detail"]
    assert alice.get("/api/ai/models").json()["configured"] is False


def test_preview_and_confirm_flows(alice, monkeypatch):
    use(monkeypatch, [GOOD, SYLLABUS])
    todo = alice.post("/api/ai/todos/preview", json={"text": "read ch1", "model": "nvidia/x-y_1.0"})
    syllabus = alice.post("/api/ai/syllabus/preview", json={"text": "Unit 1 ..."})
    assert todo.status_code == 200 and syllabus.status_code == 200
    assert alice.post("/api/ai/todos/preview", json={"text": "abc", "model": "bad model!"}).status_code == 422
    assert alice.get("/api/nodes").json() == []  # previews save nothing
    assert alice.post("/api/ai/todos/confirm", json={"plan": todo.json()}).json()["created"] == 7
    assert alice.post("/api/ai/syllabus/confirm", json={"plan": syllabus.json()}).json()["created"] == 4
    tree = {n["title"]: n for n in alice.get("/api/tree").json()}
    assert tree["OS"]["items_total"] == 3 and tree["Week"]["items_total"] == 3  # syllabus units / todo subtasks + milestone
    deep = {"title": "n"}
    for _ in range(7):
        deep = {"title": "n", "children": [deep]}
    assert alice.post("/api/ai/syllabus/confirm", json={"plan": {"subject": "x", "units": [deep]}}).status_code == 400
    assert alice.post("/api/ai/syllabus/confirm", json={"plan": {"subject": "x", "units": [{"title": str(i)} for i in range(501)]}}).status_code == 400
