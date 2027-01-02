import pytest

from app.ai import client as ac
from app.ai.schemas import TodoPlan


def test_no_hidden_sdk_retry():
    assert ac.get_client("k").max_retries == 0
    assert ac.get_gemini_client("k").max_retries == 0


def test_no_repair_attempt_after_deadline(monkeypatch):
    calls = []

    class Fake:
        def __init__(self):
            self.chat = self.completions = self

        def create(self, **kwargs):
            calls.append(1)
            message = type("M", (), {"content": "not json"})
            return type("R", (), {"choices": [type("C", (), {"message": message})]})

    monkeypatch.setattr(ac, "get_client", Fake)
    monkeypatch.setattr(ac, "REPAIR_DEADLINE", -1)
    with pytest.raises(ac.AIError):
        ac.chat_json("m", "s", "t", TodoPlan)
    assert len(calls) == 1
