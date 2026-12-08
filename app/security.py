import base64
import os

from cryptography.fernet import Fernet, InvalidToken


def _get_key() -> bytes:
    raw = os.environ.get("ENCRYPTION_KEY", "")
    if not raw:
        # Fallback: derive a key from SESSION_SECRET so dev works without
        # ENCRYPTION_KEY. Production must set ENCRYPTION_KEY explicitly.
        from hashlib import sha256

        return base64.urlsafe_b64encode(sha256(
            os.environ.get("SESSION_SECRET", "dev-secret-change-me").encode("utf-8")
        ).digest())
    try:
        return base64.urlsafe_b64decode(raw)
    except Exception:
        return raw.encode("utf-8")


_fernet = Fernet(_get_key())


def encrypt(value: str) -> str:
    """Encrypt a string. Returns base64-encoded ciphertext."""
    return _fernet.encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt(token: str) -> str | None:
    """Decrypt a base64-encoded ciphertext. Returns None on failure."""
    try:
        return _fernet.decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return None
