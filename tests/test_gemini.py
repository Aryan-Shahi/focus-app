import openai

import app.ai.client as ac
from app.ai.schemas import TodoPlan
from tests.test_ai import GOOD, FakeClient, api_error


def test_gemini_models_use_the_gemini_client(monkeypatch):
    fake = FakeClient([GOOD])
    monkeypatch.setattr(ac, "get_gemini_client", lambda: fake)
    monkeypatch.setattr(ac, "get_client", lambda: (_ for _ in ()).throw(AssertionError("wrong provider")))
    assert ac.chat_json("gemini-3.8-flash", "s", "t", TodoPlan).groups
    assert "extra_body" not in fake.calls[0]


def test_gemini_errors_name_gemini(monkeypatch):
    for cls, code in [(openai.RateLimitError, 429), (openai.BadRequestError, 400)]:
        monkeypatch.setattr(ac, "get_gemini_client", lambda: FakeClient([api_error(cls, code)]))
        try:
            ac.chat_json("gemini-3.8-flash", "s", "t", TodoPlan)
        except ac.AIError as exc:
            assert "Gemini" in exc.message and "boom" not in exc.message


def test_missing_gemini_key(alice):
    r = alice.post("/api/ai/todos/preview", json={"text": "buy milk", "model": "gemini-3.8-flash"})
    assert r.status_code == 503 and "GEMINI_API_KEY" in r.json()["detail"]
    info = alice.get("/api/ai/models").json()
    assert info["providers"] == {"nvidia": False, "gemini": False} and info["gemini_models"]
