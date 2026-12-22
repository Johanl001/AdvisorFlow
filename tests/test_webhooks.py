import hashlib
import hmac
import json

from starlette.testclient import TestClient

from app.main import app


def _payload(sender="+91 98765 01234", text="Please pause my SIP"):
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "messages": [
                                {
                                    "from": sender,
                                    "type": "text",
                                    "text": {"body": text},
                                }
                            ],
                        },
                    }
                ]
            }
        ],
    }


def _signature(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(
        secret.encode("utf-8"), body, hashlib.sha256
    ).hexdigest()


def test_whatsapp_verify_challenge(monkeypatch):
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "webhook-token")
    client = TestClient(app)
    resp = client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong",
            "hub.challenge": "challenge123",
        },
    )
    assert resp.status_code == 403

    resp = client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "webhook-token",
            "hub.challenge": "challenge123",
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.text == "challenge123"


def test_whatsapp_invalid_signature(monkeypatch):
    monkeypatch.setenv("WHATSAPP_APP_SECRET", "secret")
    client = TestClient(app)
    body = json.dumps(_payload()).encode("utf-8")
    resp = client.post(
        "/webhooks/whatsapp",
        content=body,
        headers={"x-hub-signature-256": "sha256=deadbeef"},
    )
    assert resp.status_code == 401, resp.text


def test_whatsapp_ingestion(monkeypatch):
    monkeypatch.setenv("WHATSAPP_APP_SECRET", "secret")
    client = TestClient(app)
    body = json.dumps(_payload()).encode("utf-8")
    resp = client.post(
        "/webhooks/whatsapp",
        content=body,
        headers={"x-hub-signature-256": _signature("secret", body)},
    )
    assert resp.status_code == 200, resp.text

    from app import repos

    account_id = 1  # demo account is first
    messages = repos.messages.get_messages(account_id)
    whatsapp_msgs = [
        m for m in messages if m["channel"] == "whatsapp" and m["sender"] == "+91 98765 01234"
    ]
    assert len(whatsapp_msgs) == 1
    assert whatsapp_msgs[0]["text"] == "Please pause my SIP"
    assert whatsapp_msgs[0]["status"] == "new"

    # Same phone number resolves to the existing client (no duplicate)
    body2 = json.dumps(_payload(text="Another message")).encode("utf-8")
    client.post(
        "/webhooks/whatsapp",
        content=body2,
        headers={"x-hub-signature-256": _signature("secret", body2)},
    )
    msgs = [
        m
        for m in repos.messages.get_messages(account_id)
        if m["channel"] == "whatsapp" and m["sender"] == "+91 98765 01234"
    ]
    assert len(msgs) == 2


def test_whatsapp_without_secret_accepted(monkeypatch):
    monkeypatch.delenv("WHATSAPP_APP_SECRET", raising=False)
    client = TestClient(app)
    body = json.dumps(_payload()).encode("utf-8")
    resp = client.post(
        "/webhooks/whatsapp",
        content=body,
    )
    assert resp.status_code == 200, resp.text
