from fastapi.testclient import TestClient

from app.main import app


def test_large_assets_are_compressed():
    res = TestClient(app).get("/app.js", headers={"Accept-Encoding": "gzip"})
    assert res.status_code == 200
    assert res.headers["content-encoding"] == "gzip"
    assert res.headers["cache-control"] == "no-cache"
