import hashlib
from datetime import UTC, datetime

from app import db


def create_api_key(account_id, scopes=""):
    import secrets

    key = secrets.token_urlsafe(32)
    key_hash = hashlib.sha256(key.encode("utf-8")).hexdigest()
    conn = db.connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO api_keys (account_id, key_hash, scopes, created_at) VALUES (?, ?, ?, ?)",
            (account_id, key_hash, scopes, datetime.now(UTC).replace(tzinfo=None).isoformat()),
        )
        conn.commit()
        return key
    finally:
        conn.close()


def verify_api_key(key):
    key_hash = hashlib.sha256(key.encode("utf-8")).hexdigest()
    conn = db.connect()
    try:
        cur = conn.cursor()
        row = cur.execute(
            "SELECT account_id FROM api_keys WHERE key_hash = ?", (key_hash,)
        ).fetchone()
        if not row:
            return None
        cur.execute(
            "UPDATE api_keys SET last_used = ? WHERE key_hash = ?",
            (datetime.now(UTC).replace(tzinfo=None).isoformat(), key_hash),
        )
        conn.commit()
        return row["account_id"]
    finally:
        conn.close()


def get_api_keys(account_id):
    conn = db.connect()
    try:
        cur = conn.cursor()
        rows = cur.execute(
            "SELECT id, scopes, created_at, last_used FROM api_keys WHERE account_id = ? ORDER BY created_at DESC",
            (account_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def delete_api_key(account_id, key_id):
    conn = db.connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "DELETE FROM api_keys WHERE id = ? AND account_id = ?", (key_id, account_id)
        )
        conn.commit()
    finally:
        conn.close()
