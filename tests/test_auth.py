from app import auth, repos


def _csrf_headers(client):
    token = client.cookies.get("csrf_token")
    return {"X-CSRF-Token": token} if token else {}


def test_register_and_login(client):
    # Register a new account
    resp = client.post("/api/auth/register", json={
        "name": "Test Owner",
        "email": "owner@test.local",
        "password": "securepassword123",
    })
    assert resp.status_code == 201, resp.text
    assert resp.json()["ok"] is True

    # Login with valid credentials
    resp = client.post("/api/auth/login", json={
        "email": "owner@test.local",
        "password": "securepassword123",
    })
    assert resp.status_code == 200, resp.text
    assert resp.json()["ok"] is True
    assert "session" in resp.cookies

    # Login with invalid password
    resp = client.post("/api/auth/login", json={
        "email": "owner@test.local",
        "password": "wrongpassword",
    })
    assert resp.status_code == 401

    # Login with nonexistent email
    resp = client.post("/api/auth/login", json={
        "email": "nonexistent@test.local",
        "password": "securepassword123",
    })
    assert resp.status_code == 401


def test_protected_route_requires_auth(client):
    resp = client.get("/api/messages")
    assert resp.status_code == 401
    assert "error" in resp.json()


def test_logout(client):
    client.post("/api/auth/register", json={
        "name": "Test Owner",
        "email": "owner@test.local",
        "password": "securepassword123",
    })
    client.post("/api/auth/login", json={
        "email": "owner@test.local",
        "password": "securepassword123",
    })
    resp = client.post("/api/auth/logout", headers=_csrf_headers(client))
    assert resp.status_code == 200
    # Session cookie should be cleared
    assert "session" not in resp.cookies


def test_account_scoping(client):
    """Data from one account must not be visible to another."""
    # Create two accounts
    client.post("/api/auth/register", json={
        "name": "Owner A",
        "email": "a@test.local",
        "password": "pass1234",
    })
    client.post("/api/auth/register", json={
        "name": "Owner B",
        "email": "b@test.local",
        "password": "pass1234",
    })

    # Login as A
    client.post("/api/auth/login", json={"email": "a@test.local", "password": "pass1234"})
    client.post("/api/messages", json={
        "channel": "whatsapp",
        "sender": "Client A",
        "text": "Message from account A",
    }, headers=_csrf_headers(client))
    msgs_a = client.get("/api/messages").json()
    assert len(msgs_a) == 1
    assert msgs_a[0]["sender"] == "Client A"

    # Login as B
    client.post("/api/auth/login", json={"email": "b@test.local", "password": "pass1234"})
    msgs_b = client.get("/api/messages").json()
    assert len(msgs_b) == 0  # Account B should not see Account A's messages


def test_authenticate_account_helper():
    auth.create_account("Direct", "direct@test.local", "pass1234", role="agent")
    acc = auth.authenticate_account("direct@test.local", "pass1234")
    assert acc is not None
    assert acc["role"] == "agent"

    bad = auth.authenticate_account("direct@test.local", "wrong")
    assert bad is None

    token = auth.create_session_token(acc["id"])
    parsed = auth.parse_session_token(token)
    assert parsed == acc["id"]


def test_api_key_create_verify_delete(client):
    client.post("/api/auth/register", json={
        "name": "Key Owner",
        "email": "key@test.local",
        "password": "pass1234",
    })
    client.post("/api/auth/login", json={"email": "key@test.local", "password": "pass1234"})

    # Create API key
    resp = client.post(
        "/api/api-keys", json={"scopes": "messages:read"}, headers=_csrf_headers(client)
    )
    assert resp.status_code == 201, resp.text
    key = resp.json()["key"]
    assert key

    # List keys
    resp = client.get("/api/api-keys")
    assert resp.status_code == 200
    assert len(resp.json()) == 1

    # Verify the key directly
    account_id = repos.api_keys.verify_api_key(key)
    assert account_id is not None

    # Delete the key
    key_id = resp.json()  # not returned; fetch again
    resp = client.get("/api/api-keys")
    key_id = resp.json()[0]["id"]
    resp = client.delete(f"/api/api-keys/{key_id}", headers=_csrf_headers(client))
    assert resp.status_code == 200

    resp = client.get("/api/api-keys")
    assert len(resp.json()) == 0
