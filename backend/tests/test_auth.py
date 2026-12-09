def test_register_login_me_flow(client):
    resp = client.post(
        "/api/auth/register",
        json={"email": "flow@example.com", "password": "password123", "name": "Flow User"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == "flow@example.com"
    token = body["access_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["name"] == "Flow User"

    login = client.post(
        "/api/auth/login",
        json={"email": "flow@example.com", "password": "password123"},
    )
    assert login.status_code == 200
    assert login.json()["access_token"]


def test_register_duplicate_email_rejected(client):
    resp = client.post(
        "/api/auth/register",
        json={"email": "demo@interviewcoach.demo", "password": "password123", "name": "Copy"},
    )
    assert resp.status_code == 409


def test_login_wrong_password_rejected(client):
    resp = client.post(
        "/api/auth/login",
        json={"email": "demo@interviewcoach.demo", "password": "wrong-password"},
    )
    assert resp.status_code == 401


def test_demo_account_is_seeded(client, demo_headers):
    me = client.get("/api/auth/me", headers=demo_headers)
    assert me.status_code == 200
    assert me.json()["email"] == "demo@interviewcoach.demo"


def test_protected_route_requires_token(client):
    assert client.get("/api/questions").status_code == 401
    assert client.get("/api/auth/me").status_code == 401
    bad = client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-token"})
    assert bad.status_code == 401
