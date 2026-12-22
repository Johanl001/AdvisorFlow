import hashlib
import hmac
import os
import time
from datetime import UTC, datetime
from functools import wraps

import bcrypt

from app import db, repos

SESSION_SECRET = os.environ.get("SESSION_SECRET")
if not SESSION_SECRET or SESSION_SECRET == "dev-secret-change-me":
    raise RuntimeError(
        "SESSION_SECRET must be set to a strong, non-default value "
        "(see .env.example)"
    )
SESSION_TTL_SECONDS = 7 * 24 * 60 * 60  # 7 days

ROLES = ("owner", "admin", "agent", "viewer")


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


def _sign(value: str) -> str:
    return hmac.new(
        SESSION_SECRET.encode("utf-8"), value.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def create_session_token(account_id: int) -> str:
    timestamp = str(int(time.time()))
    payload = f"{account_id}:{timestamp}"
    signature = _sign(payload)
    return f"{payload}:{signature}"


def parse_session_token(token: str) -> int | None:
    try:
        parts = token.split(":")
        if len(parts) != 3:
            return None
        account_id, timestamp, signature = parts
        expected = _sign(f"{account_id}:{timestamp}")
        if not hmac.compare_digest(signature, expected):
            return None
        if int(time.time()) - int(timestamp) > SESSION_TTL_SECONDS:
            return None
        return int(account_id)
    except (ValueError, IndexError):
        return None


def authenticate_account(email: str, password: str):
    row = repos.accounts.get_account_by_email(email.lower())
    if not row:
        return None
    if not _verify_password(password, row["password_hash"]):
        return None
    return row


def create_account(name: str, email: str, password: str, role: str = "owner"):
    if role not in ROLES:
        raise ValueError(f"Invalid role: {role}")
    return repos.accounts.create_account(
        name,
        email.lower(),
        _hash_password(password),
        role,
        datetime.now(UTC).replace(tzinfo=None).isoformat(),
    )


def get_account(account_id: int):
    return repos.accounts.get_account(account_id)


def require_role(*allowed_roles):
    def decorator(func):
        @wraps(func)
        async def wrapper(request, *args, **kwargs):
            account_id = get_current_account_id(request)
            if account_id is None:
                return db.json_error("Authentication required", 401)
            account = get_account(account_id)
            if account is None or account["role"] not in allowed_roles:
                return db.json_error("Insufficient permissions", 403)
            return await func(request, *args, **kwargs)

        return wrapper

    return decorator


def get_current_account_id(request) -> int | None:
    token = request.cookies.get("session")
    if not token:
        auth = request.headers.get("authorization", "")
        if auth.startswith("Bearer "):
            token = auth[7:]
    if not token:
        return None
    return parse_session_token(token)
