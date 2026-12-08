from datetime import datetime

import hashlib
import hmac
import json
import os

from starlette.applications import Starlette
from starlette.routing import Route, Mount
from starlette.staticfiles import StaticFiles
from starlette.requests import Request
from starlette.responses import JSONResponse, HTMLResponse, RedirectResponse, PlainTextResponse
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from pydantic import BaseModel, Field, ValidationError

from app import db, agent, churn, auth, tools, rate_limit


def _validate(body: dict, model: type[BaseModel]):
    try:
        return model(**body), None
    except ValidationError as exc:
        return None, db.json_error(exc.errors()[0]["msg"] if exc.errors() else "Invalid input", 400)


class LoginBody(BaseModel):
    email: str = Field(min_length=1)
    password: str = Field(min_length=1)


class RegisterBody(BaseModel):
    name: str = Field(min_length=1)
    email: str = Field(min_length=1)
    password: str = Field(min_length=6)


class MessageBody(BaseModel):
    channel: str = "whatsapp"
    sender: str = ""
    text: str = Field(min_length=1)


class ApproveBody(BaseModel):
    review_seconds: float = 0
    draft_reply: str = ""


class ApiKeyBody(BaseModel):
    scopes: str = ""


def _client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        path = request.url.path
        if path.startswith("/api/messages"):
            bucket = "message"
        elif path.startswith("/api/auth"):
            bucket = "auth"
        elif path.startswith("/api/"):
            bucket = "api"
        else:
            bucket = None

        if bucket:
            key = f"{bucket}:{_client_key(request)}"
            if not rate_limit.check_rate_limit(bucket, key):
                return JSONResponse({"error": "Rate limit exceeded"}, status_code=429)

        return await call_next(request)


def require_auth(request: Request):
    account_id = auth.get_current_account_id(request)
    if account_id is None:
        return db.json_error("Authentication required", 401)
    return account_id


async def index(request: Request):
    with open("static/index.html", encoding="utf-8") as f:
        return HTMLResponse(f.read())


async def login(request: Request):
    if request.method == "GET":
        return HTMLResponse(
            "<form method='post'>"
            "<input name='email' placeholder='email'><br>"
            "<input name='password' type='password' placeholder='password'><br>"
            "<button>Login</button>"
            "</form>"
        )
    body = await request.json()
    data, err = _validate(body, LoginBody)
    if err:
        return err
    account = auth.authenticate_account(data.email, data.password)
    if not account:
        return db.json_error("Invalid credentials", 401)
    token = auth.create_session_token(account["id"])
    resp = JSONResponse({"ok": True, "account": account})
    resp.set_cookie("session", token, httponly=True, samesite="lax", max_age=auth.SESSION_TTL_SECONDS)
    return resp


async def logout(request: Request):
    resp = JSONResponse({"ok": True})
    resp.delete_cookie("session")
    return resp


async def register(request: Request):
    body = await request.json()
    data, err = _validate(body, RegisterBody)
    if err:
        return err
    try:
        account_id = auth.create_account(data.name, data.email, data.password, role="owner")
    except Exception as exc:
        return db.json_error(str(exc), 400)
    return JSONResponse({"ok": True, "account_id": account_id}, status_code=201)


async def post_message(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    body = await request.json()
    data, err = _validate(body, MessageBody)
    if err:
        return err
    msg_id = db.create_message(
        account_id, data.channel, data.sender, data.text, "new", None, None, None, None, None, 0
    )
    result = agent.run_agent(account_id, data.channel, data.sender, data.text)
    db.set_message_result(
        account_id,
        msg_id,
        result["intent"],
        result["urgency"],
        result["client_id"],
        result["summary"],
        result["draft"],
        result["agent_seconds"],
        result["status"],
    )
    return JSONResponse(db.get_message(account_id, msg_id))


async def messages(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    if request.method == "POST":
        return await post_message(request)
    return await list_messages(request, account_id)


async def list_messages(request: Request, account_id):
    conn = db.connect()
    try:
        cur = conn.cursor()
        rows = cur.execute(
            "SELECT * FROM messages WHERE account_id = ? ORDER BY created_at DESC",
            (account_id,),
        ).fetchall()
        return JSONResponse([dict(r) for r in rows])
    finally:
        conn.close()


async def approve_message_route(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    body = await request.json()
    data, err = _validate(body, ApproveBody)
    if err:
        return err
    message_id = request.path_params["message_id"]
    db.approve_message(account_id, message_id, data.review_seconds, data.draft_reply)
    return JSONResponse(db.get_message(account_id, message_id))


async def list_clients(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    return JSONResponse(db.get_clients(account_id))


async def get_client(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    return JSONResponse(db.get_client_summary(account_id, request.path_params["client_id"]))


async def get_churn(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    return JSONResponse(churn.score_all(account_id))


async def get_tasks(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    return JSONResponse(db.get_open_tasks(account_id))


async def get_stats(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    return JSONResponse(db.get_stats(account_id))


async def reset(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    db.reset_db()
    return JSONResponse({"ok": True})


async def api_keys_list(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    return JSONResponse(db.get_api_keys(account_id))


async def api_keys_create(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    body = await request.json()
    data, err = _validate(body, ApiKeyBody)
    if err:
        return err
    key = db.create_api_key(account_id, data.scopes)
    return JSONResponse({"key": key, "scopes": data.scopes}, status_code=201)


async def api_keys_delete(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    key_id = int(request.path_params["key_id"])
    db.delete_api_key(account_id, key_id)
    return JSONResponse({"ok": True})


def _resolve_whatsapp_account() -> int | None:
    """Resolve the account a WhatsApp webhook belongs to.

    Falls back to the first account in the database. Production deployments
    should route by WhatsApp Business phone number ID via a mapping table.
    """
    email = os.environ.get("WHATSAPP_ACCOUNT_EMAIL", "")
    if email:
        conn = db.connect()
        try:
            cur = conn.cursor()
            row = cur.execute(
                "SELECT id FROM accounts WHERE email = ?", (email.lower(),)
            ).fetchone()
            if row:
                return row["id"]
        finally:
            conn.close()
    conn = db.connect()
    try:
        cur = conn.cursor()
        row = cur.execute("SELECT id FROM accounts ORDER BY id LIMIT 1").fetchone()
        return row["id"] if row else None
    finally:
        conn.close()


async def whatsapp_verify(request: Request):
    """Meta webhook verification challenge (GET)."""
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge")
    expected = os.environ.get("WHATSAPP_VERIFY_TOKEN", "")
    if mode == "subscribe" and token and hmac.compare_digest(token, expected):
        return PlainTextResponse(challenge or "", status_code=200)
    return JSONResponse({"error": "Forbidden"}, status_code=403)


async def whatsapp_inbound(request: Request):
    """Inbound WhatsApp message webhook (POST).

    Verifies the X-Hub-Signature-256 header, parses the WhatsApp Cloud API
    payload, finds or creates a client by phone number, and writes an
    inbound message row. Responds 200 quickly so Meta does not redeliver.
    """
    secret = os.environ.get("WHATSAPP_APP_SECRET", "").encode("utf-8")
    signature = request.headers.get("x-hub-signature-256", "")
    body = await request.body()

    if secret:
        expected = "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()
        if not signature or not hmac.compare_digest(expected, signature):
            return JSONResponse({"error": "Invalid signature"}, status_code=401)

    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return JSONResponse({"error": "Invalid JSON"}, status_code=400)

    account_id = _resolve_whatsapp_account()
    if account_id is None:
        return JSONResponse({"error": "No account configured"}, status_code=500)

    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []):
                if msg.get("type") != "text":
                    continue
                sender = msg.get("from", "")
                text = (msg.get("text") or {}).get("body", "")
                if not sender or not text:
                    continue
                client_id = _find_or_create_client(account_id, sender)
                db.log_interaction(
                    account_id, client_id, "whatsapp", f"Inbound: {text}"
                )
                db.create_message(
                    account_id,
                    "whatsapp",
                    sender,
                    text,
                    "new",
                    None,
                    None,
                    client_id,
                    None,
                    None,
                    0,
                )
    return JSONResponse({"ok": True}, status_code=200)


def _find_or_create_client(account_id: int, phone: str) -> int:
    conn = db.connect()
    try:
        cur = conn.cursor()
        row = cur.execute(
            "SELECT id FROM clients WHERE account_id = ? AND phone = ?",
            (account_id, phone),
        ).fetchone()
        if row:
            return row["id"]
        now = datetime.utcnow().isoformat()
        cur.execute(
            "INSERT INTO clients (account_id, name, email, phone, city, risk_profile, joined_on) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (account_id, f"WhatsApp {phone}", None, phone, None, None, now),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


routes = [
    Route("/", index, methods=["GET"]),
    Route("/api/auth/login", login, methods=["GET", "POST"]),
    Route("/api/auth/logout", logout, methods=["POST"]),
    Route("/api/auth/register", register, methods=["POST"]),
    Route("/api/messages", messages, methods=["GET", "POST"]),
    Route("/api/messages/{message_id:int}/approve", approve_message_route, methods=["POST"]),
    Route("/api/clients", list_clients, methods=["GET"]),
    Route("/api/clients/{client_id:int}", get_client, methods=["GET"]),
    Route("/api/churn", get_churn, methods=["GET"]),
    Route("/api/tasks", get_tasks, methods=["GET"]),
    Route("/api/stats", get_stats, methods=["GET"]),
    Route("/api/reset", reset, methods=["POST"]),
    Route("/api/api-keys", api_keys_list, methods=["GET"]),
    Route("/api/api-keys", api_keys_create, methods=["POST"]),
    Route("/api/api-keys/{key_id:int}", api_keys_delete, methods=["DELETE"]),
    Route("/webhooks/whatsapp", whatsapp_verify, methods=["GET"]),
    Route("/webhooks/whatsapp", whatsapp_inbound, methods=["POST"]),
    Mount("/static", app=StaticFiles(directory="static"), name="static"),
]

db.init_db()
app = Starlette(routes=routes, middleware=[Middleware(RateLimitMiddleware)])
