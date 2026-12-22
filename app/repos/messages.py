from datetime import UTC, datetime

from app import db


def log_interaction(account_id, client_id, channel, summary):
    conn = db.connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO interactions (account_id, client_id, channel, summary, created_at) VALUES (?,?,?,?,?)",
            (account_id, client_id, channel, summary, datetime.now(UTC).replace(tzinfo=None).isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def create_task(account_id, client_id, title, due_date, priority):
    conn = db.connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO tasks (account_id, client_id, title, due_date, priority, status, created_at) VALUES (?,?,?,?,?,?,?)",
            (account_id, client_id, title, due_date, priority, "open", datetime.now(UTC).replace(tzinfo=None).isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def create_message(account_id, channel, sender, text, status, intent, urgency, client_id, summary, draft_reply, agent_seconds):
    conn = db.connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO messages (account_id, channel, sender, text, status, intent, urgency, client_id, summary, draft_reply, agent_seconds, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (account_id, channel, sender, text, status, intent, urgency, client_id, summary, draft_reply, agent_seconds, datetime.now(UTC).replace(tzinfo=None).isoformat()),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_messages(account_id):
    conn = db.connect()
    try:
        cur = conn.cursor()
        rows = cur.execute(
            "SELECT * FROM messages WHERE account_id = ? ORDER BY created_at DESC",
            (account_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_message(account_id, message_id):
    conn = db.connect()
    try:
        cur = conn.cursor()
        row = cur.execute(
            "SELECT * FROM messages WHERE id = ? AND account_id = ?", (message_id, account_id)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def approve_message(account_id, message_id, review_seconds, draft_reply):
    conn = db.connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "UPDATE messages SET status = 'approved', review_seconds = ?, draft_reply = ? WHERE id = ? AND account_id = ?",
            (review_seconds, draft_reply, message_id, account_id),
        )
        conn.commit()
    finally:
        conn.close()


def set_message_result(account_id, message_id, intent, urgency, client_id, summary, draft_reply, agent_seconds, status):
    conn = db.connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "UPDATE messages SET intent = ?, urgency = ?, client_id = ?, summary = ?, draft_reply = ?, agent_seconds = ?, status = ? WHERE id = ? AND account_id = ?",
            (intent, urgency, client_id, summary, draft_reply, agent_seconds, status, message_id, account_id),
        )
        conn.commit()
    finally:
        conn.close()


def get_open_tasks(account_id):
    conn = db.connect()
    try:
        cur = conn.cursor()
        rows = cur.execute(
            "SELECT id, client_id, title, due_date, priority, status, created_at FROM tasks "
            "WHERE account_id = ? AND status = 'open' ORDER BY due_date ASC",
            (account_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_stats(account_id):
    conn = db.connect()
    try:
        cur = conn.cursor()
        processed = cur.execute(
            "SELECT COUNT(*) FROM messages WHERE account_id = ? AND status IN ('processed', 'approved')",
            (account_id,),
        ).fetchone()[0]
        avg_agent = cur.execute(
            "SELECT AVG(agent_seconds) FROM messages WHERE account_id = ? AND agent_seconds IS NOT NULL",
            (account_id,),
        ).fetchone()[0] or 0
        avg_review = cur.execute(
            "SELECT AVG(review_seconds) FROM messages WHERE account_id = ? AND review_seconds IS NOT NULL",
            (account_id,),
        ).fetchone()[0] or 0
        baseline = 13  # find_client + log_interaction + create_task + draft_reply
        total_hours_saved = cur.execute(
            "SELECT agent_seconds, review_seconds FROM messages WHERE account_id = ? AND status IN ('processed','approved')",
            (account_id,),
        ).fetchall()
        hours_saved = sum(
            (baseline - (row[0] + row[1]) / 60) / 60 for row in total_hours_saved
        )
        return {
            "messages_processed": processed,
            "average_agent_seconds": round(avg_agent, 1),
            "average_review_seconds": round(avg_review, 1),
            "average_baseline_minutes": baseline,
            "total_hours_saved": round(hours_saved, 2),
        }
    finally:
        conn.close()
