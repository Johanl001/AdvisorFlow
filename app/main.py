import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from datetime import UTC, datetime

from pydantic import BaseModel, Field, ValidationError
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import (
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
)
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from app import agent, auth, churn, db, rate_limit, repos
from app.observability import (
    APP_VERSION,
    ObservabilityMiddleware,
    get_logger,
    metrics,
    setup_logging,
)

setup_logging()
logger = get_logger("advisorflow")
logger.info("advisorflow starting", extra={"version": APP_VERSION})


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


class CSRFMiddleware(BaseHTTPMiddleware):
    """Double-submit CSRF protection for session-authenticated mutations.

    Exempts stateless API-key calls (Authorization: Bearer) and WhatsApp
    webhooks (HMAC-signature verified). Safe methods (GET/HEAD/OPTIONS) are
    never checked.
    """

    SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}  # noqa: RUF012  # read-only class constant
    EXEMPT_PATHS = ("/api/auth/login", "/api/auth/register", "/webhooks/whatsapp")

    async def dispatch(self, request, call_next):
        if (
            request.method not in self.SAFE_METHODS
            and request.url.path.startswith("/api/")
            and not request.url.path.startswith(self.EXEMPT_PATHS)
        ):
            auth_header = request.headers.get("authorization", "")
            if auth_header.startswith("Bearer "):
                return await call_next(request)
            session_cookie = request.cookies.get("session")
            if session_cookie:
                csrf_cookie = request.cookies.get("csrf_token")
                csrf_header = request.headers.get("x-csrf-token", "")
                if not csrf_cookie or not csrf_header or csrf_cookie != csrf_header:
                    return db.json_error("CSRF token missing or invalid", 403)
        return await call_next(request)


def require_auth(request: Request):
    account_id = auth.get_current_account_id(request)
    if account_id is None:
        return db.json_error("Authentication required", 401)
    return account_id


with open("static/index.html", encoding="utf-8") as _f:
    _INDEX_HTML = _f.read()


async def index(request: Request):
    return HTMLResponse(_INDEX_HTML)


async def health(request: Request):
    """Health check endpoint for deployment monitoring.

    Verifies database connectivity and reports service status.
    Used by load balancers and monitoring systems.
    """
    db_status = "ok"
    try:
        conn = db.connect()
        conn.execute("SELECT 1")
        conn.close()
    except Exception:  # health endpoint reports degraded, never crashes  # noqa: BLE001
        db_status = "error"

    overall = "ok" if db_status == "ok" else "degraded"

    return JSONResponse(
        {
            "status": overall,
            "database": db_status,
            "version": APP_VERSION,
            "openrouter_configured": bool(os.environ.get("OPENROUTER_API_KEY")),
        }
    )


async def version(request: Request):
    """Service version identification endpoint."""
    return JSONResponse({"version": APP_VERSION})


async def metrics_endpoint(request: Request):
    """Simple text-format request latency metrics for monitoring scrapers."""
    data = metrics.snapshot()
    lines: list[str] = []
    for key, value in data.items():
        method, path = key.split(" ", 1)
        total_ms = value["avg_latency_ms"] * value["requests"]
        lines.append(
            f'advisorflow_requests_total{{method="{method}",path="{path}"}} '
            f"{value['requests']}"
        )
        lines.append(
            f'advisorflow_request_duration_ms_sum{{method="{method}",path="{path}"}} '
            f"{total_ms}"
        )
    return PlainTextResponse("\n".join(lines) + "\n", media_type="text/plain")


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
    csrf_token = secrets.token_urlsafe(32)
    resp = JSONResponse({"ok": True, "account": account})
    secure = os.environ.get("APP_ENV", "development") == "production"
    resp.set_cookie(
        "session",
        token,
        httponly=True,
        samesite="lax",
        max_age=auth.SESSION_TTL_SECONDS,
        secure=secure,
    )
    resp.set_cookie(
        "csrf_token",
        csrf_token,
        httponly=False,
        samesite="lax",
        secure=secure,
        path="/",
    )
    return resp


async def logout(request: Request):
    resp = JSONResponse({"ok": True})
    resp.delete_cookie("session")
    resp.delete_cookie("csrf_token")
    return resp


async def register(request: Request):
    body = await request.json()
    data, err = _validate(body, RegisterBody)
    if err:
        return err
    try:
        account_id = auth.create_account(data.name, data.email, data.password, role="owner")
    except ValueError as exc:
        return db.json_error(str(exc), 400)
    except sqlite3.IntegrityError:
        return db.json_error("Account already exists", 400)
    return JSONResponse({"ok": True, "account_id": account_id}, status_code=201)


async def post_message(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    body = await request.json()
    data, err = _validate(body, MessageBody)
    if err:
        return err
    msg_id = repos.messages.create_message(
        account_id, data.channel, data.sender, data.text, "new", None, None, None, None, None, 0
    )
    result = agent.run_agent(account_id, data.channel, data.sender, data.text)
    repos.messages.set_message_result(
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
    repos.audit.write_audit(
        account_id,
        f"account:{account_id}",
        "message_created",
        "message",
        msg_id,
        {
            "channel": data.channel,
            "sender": data.sender,
            "intent": result["intent"],
            "status": result["status"],
        },
    )
    return JSONResponse(repos.messages.get_message(account_id, msg_id))


async def messages(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    if request.method == "POST":
        return await post_message(request)
    return await list_messages(request, account_id)


async def list_messages(request: Request, account_id):
    return JSONResponse(repos.messages.get_messages(account_id))


async def approve_message_route(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    body = await request.json()
    data, err = _validate(body, ApproveBody)
    if err:
        return err
    message_id = request.path_params["message_id"]
    repos.messages.approve_message(account_id, message_id, data.review_seconds, data.draft_reply)
    repos.audit.write_audit(
        account_id,
        f"account:{account_id}",
        "message_approved",
        "message",
        int(message_id),
        {"review_seconds": data.review_seconds},
    )
    return JSONResponse(repos.messages.get_message(account_id, message_id))


async def list_clients(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    return JSONResponse(repos.clients.get_clients(account_id))


async def get_client(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    return JSONResponse(repos.clients.get_client_summary(account_id, request.path_params["client_id"]))


async def get_churn(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    return JSONResponse(churn.score_all(account_id))


async def get_tasks(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    return JSONResponse(repos.messages.get_open_tasks(account_id))


async def get_stats(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    return JSONResponse(repos.messages.get_stats(account_id))


async def reset(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    if os.environ.get("ADVISORFLOW_ALLOW_RESET", "0") != "1":
        return db.json_error("Reset is disabled in this environment", 403)
    account = auth.get_account(account_id)
    if not account or account["role"] != "owner":
        return db.json_error("Insufficient permissions", 403)
    db.reset_db()
    return JSONResponse({"ok": True})


async def api_keys_list(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    return JSONResponse(repos.api_keys.get_api_keys(account_id))


async def api_keys_create(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    body = await request.json()
    data, err = _validate(body, ApiKeyBody)
    if err:
        return err
    key = repos.api_keys.create_api_key(account_id, data.scopes)
    repos.audit.write_audit(
        account_id,
        f"account:{account_id}",
        "api_key_created",
        "api_key",
        None,
        {"scopes": data.scopes},
    )
    return JSONResponse({"key": key, "scopes": data.scopes}, status_code=201)


async def api_keys_delete(request: Request):
    account_id = require_auth(request)
    if isinstance(account_id, JSONResponse):
        return account_id
    key_id = int(request.path_params["key_id"])
    repos.api_keys.delete_api_key(account_id, key_id)
    repos.audit.write_audit(
        account_id,
        f"account:{account_id}",
        "api_key_deleted",
        "api_key",
        key_id,
    )
    return JSONResponse({"ok": True})


def _resolve_whatsapp_account() -> int | None:
    """Resolve the account a WhatsApp webhook belongs to.

    Falls back to the first account in the database. Production deployments
    should route by WhatsApp Business phone number ID via a mapping table.
    """
    email = os.environ.get("WHATSAPP_ACCOUNT_EMAIL", "")
    if email:
        row = repos.accounts.get_account_by_email(email)
        if row:
            return row["id"]
    return repos.accounts.get_any_account_id()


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
                repos.messages.log_interaction(
                    account_id, client_id, "whatsapp", f"Inbound: {text}"
                )
                repos.messages.create_message(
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
    repos.audit.write_audit(
        account_id,
        "whatsapp_webhook",
        "webhook_received",
        "webhook",
        None,
        {"processed": True},
    )
    return JSONResponse({"ok": True}, status_code=200)


def _find_or_create_client(account_id: int, phone: str) -> int:
    row = repos.clients.get_client_by_phone(account_id, phone)
    if row:
        return row["id"]
    now = datetime.now(UTC).replace(tzinfo=None).isoformat()
    return repos.clients.create_client(
        account_id, f"WhatsApp {phone}", None, phone, None, None, now
    )


routes = [
    Route("/", index, methods=["GET"]),
    Route("/health", health, methods=["GET"]),
    Route("/version", version, methods=["GET"]),
    Route("/metrics", metrics_endpoint, methods=["GET"]),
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
app = Starlette(
    routes=routes,
    middleware=[
        Middleware(ObservabilityMiddleware),
        Middleware(RateLimitMiddleware),
        Middleware(CSRFMiddleware),
    ],
)
