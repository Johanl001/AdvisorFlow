import os
import sqlite3
from datetime import UTC, datetime

import bcrypt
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
    """CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        account_id INTEGER NOT NULL,
        actor TEXT NOT NULL,
        action TEXT NOT NULL,
        target_type TEXT NOT NULL,
        target_id INTEGER,
        details_json TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY (account_id) REFERENCES accounts(id)
    )""",
]


def connect():
    conn = sqlite3.connect(_db_path(), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 30000")
    conn.execute("PRAGMA journal_mode = WAL")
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
        for table in ("messages", "tasks", "interactions", "transactions", "sips", "holdings", "clients", "api_keys", "audit_logs", "accounts"):
            cur.execute(f"DROP TABLE IF EXISTS {table}")
        for stmt in SCHEMA:
            cur.execute(stmt)
        _seed(cur)
        conn.commit()
    finally:
        conn.close()


def _seed(cur):
    now = datetime.now(UTC).replace(tzinfo=None).isoformat()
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
