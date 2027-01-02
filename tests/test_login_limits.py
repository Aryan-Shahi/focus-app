from app.routers import auth
from tests.conftest import make_client


def test_expired_failures_are_dropped_and_limit_still_works():
    client = make_client("c@example.com")
    body = {"email": "c@example.com", "password": "passw0rd!"}
    auth.failures["c@example.com"] = [0.0]
    assert client.post("/api/auth/login", json=body).status_code == 200
    assert "c@example.com" not in auth.failures
    wrong = {**body, "password": "wrongpass1"}
    codes = [client.post("/api/auth/login", json=wrong).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]
