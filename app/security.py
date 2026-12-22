import base64
import os

from cryptography.fernet import Fernet, InvalidToken


def _get_key() -> bytes:
    raw = os.environ.get("ENCRYPTION_KEY", "")
    if not raw:
        raise RuntimeError(
            "ENCRYPTION_KEY must be set to a base64-encoded value "
            "(see .env.example)"
        )
    try:
        key = base64.urlsafe_b64decode(raw)
    except Exception as exc:
        raise ValueError(
            "ENCRYPTION_KEY must be valid base64 (see .env.example)"
        ) from exc
    if len(key) != 32:
        raise ValueError(
            "ENCRYPTION_KEY must decode to 32 bytes "
            "(Fernet requires a 32-byte key; see .env.example)"
        )
    return key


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
