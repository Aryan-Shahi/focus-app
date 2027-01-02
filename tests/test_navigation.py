from pathlib import Path

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"


def test_pages_use_the_shared_menu():
    for name in ("index", "inbox", "calendar", "habits", "ai", "stats"):
        html = (FRONTEND / f"{name}.html").read_text(encoding="utf-8")
        assert "<nav></nav>" in html
        assert 'src="/auth.js?v=47"' in html
    script = (FRONTEND / "auth.js").read_text(encoding="utf-8")
    for label in ("Tasks", "Habits", "AI", "Statistics"):
        assert f'"{label}"]' in script


def test_pages_are_revalidated_by_the_browser():
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)
    for path in ("/", "/habits.html", "/auth.js"):
        assert client.get(path).headers["cache-control"] == "no-cache"
