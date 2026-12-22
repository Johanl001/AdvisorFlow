def _login_owner(client):
    # The demo account (owner@demo.local / demopassword123) is pre-seeded
    # with clients by reset_db() in the conftest fixture.
    client.post("/api/auth/login", json={
        "email": "owner@demo.local",
        "password": "demopassword123",
    })
    return client.cookies.get("csrf_token")


def _post(client, path, payload, csrf_token):
    headers = {"X-CSRF-Token": csrf_token} if csrf_token else {}
    return client.post(path, json=payload, headers=headers)


def test_create_and_list_message(client):
    csrf_token = _login_owner(client)
    resp = _post(client, "/api/messages", {
        "channel": "whatsapp",
        "sender": "Priya Nair",
        "text": "Please pause my SIP for two months",
    }, csrf_token)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["id"] is not None
    assert data["sender"] == "Priya Nair"

    resp = client.get("/api/messages")
    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_create_message_requires_text(client):
    csrf_token = _login_owner(client)
    resp = _post(client, "/api/messages", {
        "channel": "whatsapp",
        "sender": "Priya Nair",
    }, csrf_token)
    assert resp.status_code == 400


def test_approve_message(client):
    csrf_token = _login_owner(client)
    resp = _post(client, "/api/messages", {
        "channel": "whatsapp",
        "sender": "Priya Nair",
        "text": "Please pause my SIP",
    }, csrf_token)
    msg_id = resp.json()["id"]

    resp = _post(client, f"/api/messages/{msg_id}/approve", {
        "review_seconds": 30,
        "draft_reply": "Sure, I will pause your SIP.",
    }, csrf_token)
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "approved"
    assert resp.json()["draft_reply"] == "Sure, I will pause your SIP."


def test_get_client_summary(client):
    _login_owner(client)
    resp = client.get("/api/clients")
    assert resp.status_code == 200
    clients = resp.json()
    assert len(clients) > 0
    client_id = clients[0]["id"]

    resp = client.get(f"/api/clients/{client_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert "profile" in data
    assert "holdings" in data
    assert "sips" in data


def test_churn_and_stats(client):
    _login_owner(client)
    resp = client.get("/api/churn")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)

    resp = client.get("/api/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert "messages_processed" in data
    assert "total_hours_saved" in data


def test_tasks(client):
    _login_owner(client)
    resp = client.get("/api/tasks")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
