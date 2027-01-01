import openai

import app.ai.client as ac
from app.ai import auto
from tests.test_ai import GOOD, FakeClient, api_error


def test_rules():
    both = ["nvidia", "gemini"]
    assert auto.candidates("todo", "x", both)[0] == "nvidia/nemotron-3-nano-30b-a3b"
    assert auto.candidates("syllabus", "x", both)[0] == "nvidia/nemotron-3-super-120b-a12b"
    assert all(m.startswith("gemini-") for m in auto.candidates("todo", "x", ["gemini"]))
    assert auto.candidates("todo", "x", both, "gemini")[0] == "gemini-3.5-flash-lite"


def use(monkeypatch, nvidia, gemini):
    n, g = FakeClient(nvidia), FakeClient(gemini)
    monkeypatch.setattr(ac, "get_client", lambda key="": n)
    monkeypatch.setattr(ac, "get_gemini_client", lambda key="": g)
    return n, g


def preview(client, model="auto"):
    return client.post("/api/ai/todos/preview", json={"text": "buy milk", "model": model})


def test_fallback_reports_models(alice, monkeypatch):
    alice.put("/api/settings/nvidia", json={"api_key": "nvidia-key-123"})
    alice.put("/api/settings/gemini", json={"api_key": "gemini-key-123"})
    n, g = use(monkeypatch, [api_error(openai.AuthenticationError, 401)], [GOOD])
    r = preview(alice)
    assert r.status_code == 200 and r.headers["x-ai-model"] == "gemini-3.5-flash-lite"
    assert r.headers["x-ai-first-choice"] == r.headers["x-ai-failed"] == "nvidia/nemotron-3-nano-30b-a3b"
    assert len(n.calls) == 1  # a bad key is not tried again
    assert alice.get("/api/nodes").json() == []


def test_gives_up_with_limit_and_manual_has_no_fallback(alice, monkeypatch):
    alice.put("/api/settings/nvidia", json={"api_key": "nvidia-key-123"})
    n, _ = use(monkeypatch, [api_error(openai.NotFoundError, 404) for _ in range(6)], [])
    r = preview(alice)
    assert r.status_code == 400 and "Auto Choose" in r.json()["detail"] and len(n.calls) <= auto.MAX_TRIES
    n, _ = use(monkeypatch, [api_error(openai.RateLimitError, 429), GOOD], [])
    assert preview(alice, "nvidia/nemotron-3-nano-30b-a3b").status_code == 429 and len(n.calls) == 1
