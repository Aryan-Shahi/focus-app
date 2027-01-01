"""Test setup. Tests ALWAYS use a throwaway SQLite file, never your real database."""
import os
import tempfile

os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["SECRET_KEY"] = "test-secret"
os.environ["ENCRYPTION_KEY"] = "test-encryption"
os.environ["NVIDIA_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["ALLOW_REGISTRATION"] = "true"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlmodel import Session, SQLModel, select

from app.config import settings

assert settings.database_url.startswith("sqlite"), "tests must never run against a real database"

from app.database import create_db_and_tables, engine
from app.main import app
from app.models import User
from app.routers import auth as auth_router


@event.listens_for(engine, "connect")
def _foreign_keys_on(con, _):
    con.execute("PRAGMA foreign_keys=ON")


@pytest.fixture(autouse=True)
def fresh_db():
    SQLModel.metadata.drop_all(engine)
    create_db_and_tables()
    auth_router.failures.clear()
    yield


def make_client(email):
    client = TestClient(app)
    assert client.post("/api/auth/register", json={"email": email, "password": "passw0rd!"}).status_code == 201
    return client


@pytest.fixture
def alice():
    return make_client("alice@example.com")


@pytest.fixture
def bob():
    return make_client("bob@example.com")


def user_id(email):
    with Session(engine) as s:
        return s.exec(select(User).where(User.email == email)).first().id


def node(client, title, node_type="folder", parent_id=None):
    r = client.post("/api/nodes", json={"title": title, "node_type": node_type, "parent_id": parent_id})
    assert r.status_code == 201, r.text
    return r.json()
