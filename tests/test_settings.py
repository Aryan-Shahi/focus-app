from sqlmodel import Session, select

import app.ai.client as ac
from app.database import engine
from app.models import ApiCredential
from tests.test_ai import GOOD, FakeClient

KEY = "gm-secret-key-1234"


def test_key_is_encrypted_masked_private_and_removable(alice, bob):
    r = alice.put("/api/settings/gemini", json={"api_key": KEY, "is_default": True})
    assert r.status_code == 200 and KEY not in r.text and r.json()["masked"].endswith("1234")
    assert KEY not in alice.get("/api/settings").text
    with Session(engine) as s:
        assert KEY not in s.exec(select(ApiCredential)).first().encrypted_key
    assert bob.get("/api/settings").json()[1]["source"] == "none"
    assert alice.get("/api/ai/models").json()["default"].startswith("gemini-")
    assert alice.delete("/api/settings/gemini").json()["source"] == "none"


def test_saved_key_is_used_for_requests(alice, monkeypatch):
    used = []
    monkeypatch.setattr(ac, "get_gemini_client", lambda key="": used.append(key) or FakeClient([GOOD]))
    alice.put("/api/settings/gemini", json={"api_key": KEY})
    assert alice.post("/api/ai/todos/preview", json={"text": "abc", "model": "gemini-3.8-flash"}).status_code == 200
    assert alice.post("/api/settings/gemini/test").json()["ok"] is True
    assert used == [KEY, KEY]


def test_bad_input_is_not_echoed(alice):
    r = alice.put("/api/settings/nvidia", json={"api_key": "bad key with spaces"})
    assert r.status_code == 400 and "spaces" not in r.text
    assert alice.put("/api/settings/nvidia", json={"model": "gemini-3.8-flash"}).status_code == 400
