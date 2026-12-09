import os
import tempfile

# Point the app at a throwaway SQLite database BEFORE importing it.
_db_file = os.path.join(tempfile.mkdtemp(prefix="ic-tests-"), "test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_db_file}"
os.environ["JWT_SECRET"] = "test-secret"
os.environ["LLM_API_KEY"] = ""  # force deterministic rubric scoring in tests

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:  # triggers lifespan: create tables + seed
        yield c


@pytest.fixture(scope="session")
def auth_headers(client):
    resp = client.post(
        "/api/auth/register",
        json={"email": "tester@example.com", "password": "password123", "name": "Tester"},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def demo_headers(client):
    resp = client.post(
        "/api/auth/login",
        json={"email": "demo@interviewcoach.demo", "password": "InterviewCoach@2026"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
