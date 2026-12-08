import bcrypt
import hashlib
import os
import sqlite3
from datetime import datetime

from starlette.responses import JSONResponse

def _db_path():
    return os.environ.get("ADVISORFLOW_DB", "advisorflow.db")

def json_error(message: str, status: int = 400):
    return JSONResponse({"error": message}, status_code=status)

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'agent',
        created_at TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS api_keys (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        account_id INTEGER NOT NULL,
        key_hash TEXT NOT NULL,
        scopes TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        last_used TEXT,
        FOREIGN KEY (account_id) REFERENCES accounts(id)
    )""",
    """CREATE TABLE IF NOT EXISTS clients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        account_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        email TEXT,
        phone TEXT,
        city TEXT,
        risk_profile TEXT,
        joined_on TEXT,
        FOREIGN KEY (account_id) REFERENCES accounts(id)
    )""",
    """CREATE TABLE IF NOT EXISTS holdings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        account_id INTEGER NOT NULL,
        client_id INTEGER NOT NULL,
        fund_name TEXT NOT NULL,
        current_value REAL NOT NULL,
        FOREIGN KEY (account_id) REFERENCES accounts(id),
        FOREIGN KEY (client_id) REFERENCES clients(id)
    )""",
    """CREATE TABLE IF NOT EXISTS sips (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        account_id INTEGER NOT NULL,
        client_id INTEGER NOT NULL,
        fund_name TEXT NOT NULL,
        amount REAL NOT NULL,
        status TEXT NOT NULL,
        failed_count INTEGER NOT NULL DEFAULT 0,
        FOREIGN KEY (account_id) REFERENCES accounts(id),
        FOREIGN KEY (client_id) REFERENCES clients(id)
    )""",
    """CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        account_id INTEGER NOT NULL,
        client_id INTEGER NOT NULL,
        type TEXT NOT NULL,
        amount REAL NOT NULL,
        date TEXT NOT NULL,
        FOREIGN KEY (account_id) REFERENCES accounts(id),
        FOREIGN KEY (client_id) REFERENCES clients(id)
    )""",
    """CREATE TABLE IF NOT EXISTS interactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        account_id INTEGER NOT NULL,
        client_id INTEGER NOT NULL,
        channel TEXT NOT NULL,
        summary TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (account_id) REFERENCES accounts(id),
        FOREIGN KEY (client_id) REFERENCES clients(id)
    )""",
    """CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        account_id INTEGER NOT NULL,
        client_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        due_date TEXT NOT NULL,
        priority TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'open',
        created_at TEXT NOT NULL,
        FOREIGN KEY (account_id) REFERENCES accounts(id),
        FOREIGN KEY (client_id) REFERENCES clients(id)
    )""",
    """CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        account_id INTEGER NOT NULL,
        channel TEXT NOT NULL,
        sender TEXT NOT NULL,
        text TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'new',
        intent TEXT,
        urgency TEXT,
        client_id INTEGER,
        summary TEXT,
        draft_reply TEXT,
        agent_seconds REAL,
        review_seconds REAL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (account_id) REFERENCES accounts(id),
        FOREIGN KEY (client_id) REFERENCES clients(id)
    )""",
]


def connect():
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = connect()
    try:
        cur = conn.cursor()
        for stmt in SCHEMA:
            cur.execute(stmt)
        if cur.execute("SELECT COUNT(*) FROM clients").fetchone()[0] == 0:
            _seed(cur)
        conn.commit()
    finally:
        conn.close()


def reset_db():
    conn = connect()
    try:
        cur = conn.cursor()
        for table in ("messages", "tasks", "interactions", "transactions", "sips", "holdings", "clients", "api_keys", "accounts"):
            cur.execute(f"DROP TABLE IF EXISTS {table}")
        for stmt in SCHEMA:
            cur.execute(stmt)
        _seed(cur)
        conn.commit()
    finally:
        conn.close()


def _seed(cur):
    now = datetime.utcnow().isoformat()
    cur.execute(
        "INSERT INTO accounts (name, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
        (
            "Demo Owner",
            "owner@demo.local",
            bcrypt.hashpw(b"demopassword123", bcrypt.gensalt()).decode("utf-8"),
            "owner",
            now,
        ),
    )
    account_id = cur.lastrowid

    clients = [
        ("Rahul Sharma", "rahul.sharma@example.com", "+91 98765 01234", "Mumbai", "Moderate", "2026-01-10"),
        ("Rahul Verma", "rahul.verma@example.com", "+91 91234 56789", "Delhi", "Moderate", "2026-02-15"),
        ("Amit Patel", "amit.patel@example.com", "+91 99887 76655", "Bangalore", "Aggressive", "2026-03-05"),
        ("Neha Desai", "neha.desai@example.com", "+91 98111 22233", "Pune", "Conservative", "2026-04-20"),
        ("Suresh Reddy", "suresh.reddy@example.com", "+91 97654 32109", "Hyderabad", "Moderate", "2026-01-25"),
        ("Priya Nair", "priya.nair@example.com", "+91 99001 12233", "Kochi", "Moderate", "2026-05-10"),
        ("Vikram Singh", "vikram.singh@example.com", "+91 98700 11223", "Jaipur", "Aggressive", "2026-06-15"),
        ("Ananya Rao", "ananya.rao@example.com", "+91 91200 33445", "Chennai", "Conservative", "2026-07-01"),
        ("Karan Joshi", "karan.joshi@example.com", "+91 99300 44556", "Ahmedabad", "Moderate", "2026-08-10"),
        ("Meera Iyer", "meera.iyer@example.com", "+91 98400 55667", "Coimbatore", "Conservative", "2026-03-22"),
        ("Rajesh Kumar", "rajesh.kumar@example.com", "+91 90100 66778", "Lucknow", "Moderate", "2026-02-28"),
        ("Pooja Shah", "pooja.shah@example.com", "+91 97800 77889", "Surat", "Aggressive", "2026-09-15"),
    ]
    client_ids = []
    for c in clients:
        cur.execute(
            "INSERT INTO clients (account_id,name,email,phone,city,risk_profile,joined_on) VALUES (?,?,?,?,?,?,?)",
            (account_id,) + c,
        )
        client_ids.append(cur.lastrowid)

    holdings = [
        (account_id, client_ids[0], "Large Cap Fund", 450000),
        (account_id, client_ids[0], "Flexi Cap Fund", 200000),
        (account_id, client_ids[1], "Large Cap Fund", 300000),
        (account_id, client_ids[2], "Mid Cap Fund", 150000),
        (account_id, client_ids[3], "Large Cap Fund", 280000),
        (account_id, client_ids[4], "Flexi Cap Fund", 350000),
        (account_id, client_ids[5], "Large Cap Fund", 500000),
        (account_id, client_ids[5], "ELSS Fund", 100000),
        (account_id, client_ids[6], "Mid Cap Fund", 220000),
        (account_id, client_ids[7], "Large Cap Fund", 400000),
        (account_id, client_ids[8], "Flexi Cap Fund", 180000),
        (account_id, client_ids[9], "ELSS Fund", 90000),
        (account_id, client_ids[10], "Large Cap Fund", 320000),
        (account_id, client_ids[11], "Mid Cap Fund", 250000),
    ]
    for h in holdings:
        cur.execute(
            "INSERT INTO holdings (account_id,client_id,fund_name,current_value) VALUES (?,?,?,?)", h
        )

    sips = [
        (account_id, client_ids[0], "Large Cap Fund", 5000, "active", 0),
        (account_id, client_ids[0], "Flexi Cap Fund", 3000, "active", 0),
        (account_id, client_ids[1], "Flexi Cap Fund", 3000, "active", 0),
        (account_id, client_ids[2], "Mid Cap Fund", 4000, "stopped", 0),
        (account_id, client_ids[3], "Large Cap Fund", 2000, "active", 3),
        (account_id, client_ids[4], "Flexi Cap Fund", 5000, "stopped", 0),
        (account_id, client_ids[5], "Large Cap Fund", 6000, "active", 0),
        (account_id, client_ids[6], "Mid Cap Fund", 4000, "active", 0),
        (account_id, client_ids[7], "Large Cap Fund", 5000, "active", 0),
        (account_id, client_ids[8], "Flexi Cap Fund", 3000, "active", 0),
        (account_id, client_ids[9], "ELSS Fund", 2000, "active", 0),
        (account_id, client_ids[10], "Large Cap Fund", 4000, "active", 0),
        (account_id, client_ids[11], "Mid Cap Fund", 3500, "stopped", 1),
    ]
    for s in sips:
        cur.execute(
            "INSERT INTO sips (account_id,client_id,fund_name,amount,status,failed_count) VALUES (?,?,?,?,?,?)",
            s,
        )

    transactions = [
        (account_id, client_ids[0], "purchase", 5000, "2026-11-01"),
        (account_id, client_ids[0], "sip", 5000, "2026-11-15"),
        (account_id, client_ids[1], "purchase", 3000, "2026-11-05"),
        (account_id, client_ids[2], "redemption", 100000, "2026-10-20"),
        (account_id, client_ids[2], "sip", 4000, "2026-09-01"),
        (account_id, client_ids[3], "sip", 2000, "2026-10-01"),
        (account_id, client_ids[3], "sip", 2000, "2026-10-15"),
        (account_id, client_ids[4], "purchase", 5000, "2026-09-10"),
        (account_id, client_ids[5], "purchase", 100000, "2026-11-10"),
        (account_id, client_ids[5], "sip", 6000, "2026-11-20"),
        (account_id, client_ids[6], "sip", 4000, "2026-11-05"),
        (account_id, client_ids[7], "purchase", 5000, "2026-11-12"),
        (account_id, client_ids[8], "sip", 3000, "2026-11-08"),
        (account_id, client_ids[9], "purchase", 2000, "2026-09-30"),
        (account_id, client_ids[10], "sip", 4000, "2026-10-20"),
        (account_id, client_ids[11], "purchase", 3500, "2026-11-01"),
    ]
    for t in transactions:
        cur.execute(
            "INSERT INTO transactions (account_id,client_id,type,amount,date) VALUES (?,?,?,?,?)",
            t,
        )

    interactions = [
        (account_id, client_ids[0], "whatsapp", "SIP increase request", "2026-11-02 10:00:00"),
        (account_id, client_ids[1], "email", "Statement request", "2026-11-03 11:00:00"),
        (account_id, client_ids[2], "whatsapp", "Redemption follow-up", "2026-10-21 09:00:00"),
        (account_id, client_ids[3], "whatsapp", "Failed SIP complaint", "2026-10-02 14:00:00"),
        (account_id, client_ids[4], "email", "KYC update reminder", "2026-09-30 16:00:00"),
        (account_id, client_ids[5], "whatsapp", "New fund inquiry", "2026-11-15 10:30:00"),
        (account_id, client_ids[6], "email", "Portfolio review", "2026-11-18 09:00:00"),
        (account_id, client_ids[7], "whatsapp", "SIP pause request", "2026-11-20 11:00:00"),
        (account_id, client_ids[8], "email", "Statement request", "2026-11-21 10:00:00"),
        (account_id, client_ids[9], "whatsapp", "General query", "2026-10-05 12:00:00"),
        (account_id, client_ids[10], "email", "KYC documents", "2026-10-10 09:00:00"),
        (account_id, client_ids[11], "whatsapp", "SIP start", "2026-11-02 10:00:00"),
    ]
    for iv in interactions:
        cur.execute(
            "INSERT INTO interactions (account_id,client_id,channel,summary,created_at) VALUES (?,?,?,?,?)",
            iv,
        )

    tasks = [
        (account_id, client_ids[0], "Increase SIP amount", "2026-11-05", "medium", "open", now),
        (account_id, client_ids[1], "Send account statement", "2026-11-06", "low", "open", now),
        (account_id, client_ids[2], "Process redemption request", "2026-10-22", "high", "open", now),
        (account_id, client_ids[3], "Resolve failed SIP", "2026-10-05", "high", "open", now),
        (account_id, client_ids[5], "Call about new fund", "2026-11-16", "medium", "open", now),
    ]
    for tk in tasks:
        cur.execute(
            "INSERT INTO tasks (account_id,client_id,title,due_date,priority,status,created_at) VALUES (?,?,?,?,?,?,?)",
            tk,
        )


def find_clients(account_id, query):
    conn = connect()
    try:
        cur = conn.cursor()
        like = f"%{query}%"
        rows = cur.execute(
            "SELECT id, name, email, phone, city FROM clients "
            "WHERE account_id = ? AND (lower(name) LIKE lower(?) OR lower(email) LIKE lower(?) OR phone LIKE ?) "
            "ORDER BY name LIMIT 5",
            (account_id, like, like, like),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_client(account_id, client_id):
    conn = connect()
    try:
        cur = conn.cursor()
        row = cur.execute(
            "SELECT * FROM clients WHERE id = ? AND account_id = ?", (client_id, account_id)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_client_summary(account_id, client_id):
    conn = connect()
    try:
        cur = conn.cursor()
        profile = dict(
            cur.execute(
                "SELECT * FROM clients WHERE id = ? AND account_id = ?", (client_id, account_id)
            ).fetchone()
        )
        holdings = [
            dict(r)
            for r in cur.execute(
                "SELECT fund_name, current_value FROM holdings WHERE client_id = ? AND account_id = ?",
                (client_id, account_id),
            ).fetchall()
        ]
        sips = [
            dict(r)
            for r in cur.execute(
                "SELECT fund_name, amount, status, failed_count FROM sips WHERE client_id = ? AND account_id = ?",
                (client_id, account_id),
            ).fetchall()
        ]
        transactions = [
            dict(r)
            for r in cur.execute(
                "SELECT type, amount, date FROM transactions WHERE client_id = ? AND account_id = ? ORDER BY date DESC LIMIT 5",
                (client_id, account_id),
            ).fetchall()
        ]
        interactions = [
            dict(r)
            for r in cur.execute(
                "SELECT channel, summary, created_at FROM interactions WHERE client_id = ? AND account_id = ? ORDER BY created_at DESC LIMIT 3",
                (client_id, account_id),
            ).fetchall()
        ]
        return {
            "profile": profile,
            "holdings": holdings,
            "sips": sips,
            "transactions": transactions,
            "interactions": interactions,
        }
    finally:
        conn.close()


def log_interaction(account_id, client_id, channel, summary):
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO interactions (account_id, client_id, channel, summary, created_at) VALUES (?,?,?,?,?)",
            (account_id, client_id, channel, summary, datetime.utcnow().isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def create_task(account_id, client_id, title, due_date, priority):
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO tasks (account_id, client_id, title, due_date, priority, status, created_at) VALUES (?,?,?,?,?,?,?)",
            (account_id, client_id, title, due_date, priority, "open", datetime.utcnow().isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def create_message(account_id, channel, sender, text, status, intent, urgency, client_id, summary, draft_reply, agent_seconds):
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO messages (account_id, channel, sender, text, status, intent, urgency, client_id, summary, draft_reply, agent_seconds, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (account_id, channel, sender, text, status, intent, urgency, client_id, summary, draft_reply, agent_seconds, datetime.utcnow().isoformat()),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_messages(account_id):
    conn = connect()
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
    conn = connect()
    try:
        cur = conn.cursor()
        row = cur.execute(
            "SELECT * FROM messages WHERE id = ? AND account_id = ?", (message_id, account_id)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def approve_message(account_id, message_id, review_seconds, draft_reply):
    conn = connect()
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
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "UPDATE messages SET intent = ?, urgency = ?, client_id = ?, summary = ?, draft_reply = ?, agent_seconds = ?, status = ? WHERE id = ? AND account_id = ?",
            (intent, urgency, client_id, summary, draft_reply, agent_seconds, status, message_id, account_id),
        )
        conn.commit()
    finally:
        conn.close()


def get_clients(account_id):
    conn = connect()
    try:
        cur = conn.cursor()
        rows = cur.execute(
            "SELECT id, name, email, phone, city, risk_profile FROM clients WHERE account_id = ? ORDER BY name",
            (account_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_open_tasks(account_id):
    conn = connect()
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
    conn = connect()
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


def create_api_key(account_id, scopes=""):
    import secrets

    key = secrets.token_urlsafe(32)
    key_hash = hashlib.sha256(key.encode("utf-8")).hexdigest()
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO api_keys (account_id, key_hash, scopes, created_at) VALUES (?, ?, ?, ?)",
            (account_id, key_hash, scopes, datetime.utcnow().isoformat()),
        )
        conn.commit()
        return key
    finally:
        conn.close()


def verify_api_key(key):
    key_hash = hashlib.sha256(key.encode("utf-8")).hexdigest()
    conn = connect()
    try:
        cur = conn.cursor()
        row = cur.execute(
            "SELECT account_id FROM api_keys WHERE key_hash = ?", (key_hash,)
        ).fetchone()
        if not row:
            return None
        cur.execute(
            "UPDATE api_keys SET last_used = ? WHERE key_hash = ?",
            (datetime.utcnow().isoformat(), key_hash),
        )
        conn.commit()
        return row["account_id"]
    finally:
        conn.close()


def get_api_keys(account_id):
    conn = connect()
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
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "DELETE FROM api_keys WHERE id = ? AND account_id = ?", (key_id, account_id)
        )
        conn.commit()
    finally:
        conn.close()
