import json as _json
from datetime import UTC, datetime

from app import db


def write_audit(account_id, actor, action, target_type, target_id=None, details=None):
    conn = db.connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO audit_logs (account_id, actor, action, target_type, target_id, details_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                account_id,
                actor,
                action,
                target_type,
                target_id,
                _json.dumps(details or {}),
                datetime.now(UTC).replace(tzinfo=None).isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
