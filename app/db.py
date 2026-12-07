import os
import sqlite3
from datetime import datetime

def _db_path():
    return os.environ.get("ADVISORFLOW_DB", "advisorflow.db")

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS clients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT,
        phone TEXT,
        city TEXT,
        risk_profile TEXT,
        joined_on TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS holdings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER NOT NULL,
        fund_name TEXT NOT NULL,
        current_value REAL NOT NULL,
        FOREIGN KEY (client_id) REFERENCES clients(id)
    )""",
    """CREATE TABLE IF NOT EXISTS sips (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER NOT NULL,
        fund_name TEXT NOT NULL,
        amount REAL NOT NULL,
        status TEXT NOT NULL,
        failed_count INTEGER NOT NULL DEFAULT 0,
        FOREIGN KEY (client_id) REFERENCES clients(id)
    )""",
    """CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER NOT NULL,
        type TEXT NOT NULL,
        amount REAL NOT NULL,
        date TEXT NOT NULL,
        FOREIGN KEY (client_id) REFERENCES clients(id)
    )""",
    """CREATE TABLE IF NOT EXISTS interactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER NOT NULL,
        channel TEXT NOT NULL,
        summary TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (client_id) REFERENCES clients(id)
    )""",
    """CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        due_date TEXT NOT NULL,
        priority TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'open',
        created_at TEXT NOT NULL,
        FOREIGN KEY (client_id) REFERENCES clients(id)
    )""",
    """CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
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
        for table in ("messages", "tasks", "interactions", "transactions", "sips", "holdings", "clients"):
            cur.execute(f"DROP TABLE IF EXISTS {table}")
        for stmt in SCHEMA:
            cur.execute(stmt)
        _seed(cur)
        conn.commit()
    finally:
        conn.close()


def _seed(cur):
    now = datetime.utcnow().isoformat()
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
            "INSERT INTO clients (name,email,phone,city,risk_profile,joined_on) VALUES (?,?,?,?,?,?)",
            c,
        )
        client_ids.append(cur.lastrowid)

    holdings = [
        (client_ids[0], "Large Cap Fund", 450000),
        (client_ids[0], "Flexi Cap Fund", 200000),
        (client_ids[1], "Large Cap Fund", 300000),
        (client_ids[2], "Mid Cap Fund", 150000),
        (client_ids[3], "Large Cap Fund", 280000),
        (client_ids[4], "Flexi Cap Fund", 350000),
        (client_ids[5], "Large Cap Fund", 500000),
        (client_ids[5], "ELSS Fund", 100000),
        (client_ids[6], "Mid Cap Fund", 220000),
        (client_ids[7], "Large Cap Fund", 400000),
        (client_ids[8], "Flexi Cap Fund", 180000),
        (client_ids[9], "ELSS Fund", 90000),
        (client_ids[10], "Large Cap Fund", 320000),
        (client_ids[11], "Mid Cap Fund", 250000),
    ]
    for h in holdings:
        cur.execute("INSERT INTO holdings (client_id,fund_name,current_value) VALUES (?,?,?)", h)

    sips = [
        (client_ids[0], "Large Cap Fund", 5000, "active", 0),
        (client_ids[0], "Flexi Cap Fund", 3000, "active", 0),
        (client_ids[1], "Flexi Cap Fund", 3000, "active", 0),
        (client_ids[2], "Mid Cap Fund", 4000, "stopped", 0),
        (client_ids[3], "Large Cap Fund", 2000, "active", 3),
        (client_ids[4], "Flexi Cap Fund", 5000, "stopped", 0),
        (client_ids[5], "Large Cap Fund", 6000, "active", 0),
        (client_ids[6], "Mid Cap Fund", 4000, "active", 0),
        (client_ids[7], "Large Cap Fund", 5000, "active", 0),
        (client_ids[8], "Flexi Cap Fund", 3000, "active", 0),
        (client_ids[9], "ELSS Fund", 2000, "active", 0),
        (client_ids[10], "Large Cap Fund", 4000, "active", 0),
        (client_ids[11], "Mid Cap Fund", 3500, "stopped", 1),
    ]
    for s in sips:
        cur.execute(
            "INSERT INTO sips (client_id,fund_name,amount,status,failed_count) VALUES (?,?,?,?,?)",
            s,
        )

    transactions = [
        (client_ids[0], "purchase", 5000, "2026-11-01"),
        (client_ids[0], "sip", 5000, "2026-11-15"),
        (client_ids[1], "purchase", 3000, "2026-11-05"),
        (client_ids[2], "redemption", 100000, "2026-10-20"),
        (client_ids[2], "sip", 4000, "2026-09-01"),
        (client_ids[3], "sip", 2000, "2026-10-01"),
        (client_ids[3], "sip", 2000, "2026-10-15"),
        (client_ids[4], "purchase", 5000, "2026-09-10"),
        (client_ids[5], "purchase", 100000, "2026-11-10"),
        (client_ids[5], "sip", 6000, "2026-11-20"),
        (client_ids[6], "sip", 4000, "2026-11-05"),
        (client_ids[7], "purchase", 5000, "2026-11-12"),
        (client_ids[8], "sip", 3000, "2026-11-08"),
        (client_ids[9], "purchase", 2000, "2026-09-30"),
        (client_ids[10], "sip", 4000, "2026-10-20"),
        (client_ids[11], "purchase", 3500, "2026-11-01"),
    ]
    for t in transactions:
        cur.execute(
            "INSERT INTO transactions (client_id,type,amount,date) VALUES (?,?,?,?)",
            t,
        )

    interactions = [
        (client_ids[0], "whatsapp", "SIP increase request", "2026-11-02 10:00:00"),
        (client_ids[1], "email", "Statement request", "2026-11-03 11:00:00"),
        (client_ids[2], "whatsapp", "Redemption follow-up", "2026-10-21 09:00:00"),
        (client_ids[3], "whatsapp", "Failed SIP complaint", "2026-10-02 14:00:00"),
        (client_ids[4], "email", "KYC update reminder", "2026-09-30 16:00:00"),
        (client_ids[5], "whatsapp", "New fund inquiry", "2026-11-15 10:30:00"),
        (client_ids[6], "email", "Portfolio review", "2026-11-18 09:00:00"),
        (client_ids[7], "whatsapp", "SIP pause request", "2026-11-20 11:00:00"),
        (client_ids[8], "email", "Statement request", "2026-11-21 10:00:00"),
        (client_ids[9], "whatsapp", "General query", "2026-10-05 12:00:00"),
        (client_ids[10], "email", "KYC documents", "2026-10-10 09:00:00"),
        (client_ids[11], "whatsapp", "SIP start", "2026-11-02 10:00:00"),
    ]
    for iv in interactions:
        cur.execute(
            "INSERT INTO interactions (client_id,channel,summary,created_at) VALUES (?,?,?,?)",
            iv,
        )

    tasks = [
        (client_ids[0], "Increase SIP amount", "2026-11-05", "medium", "open", now),
        (client_ids[1], "Send account statement", "2026-11-06", "low", "open", now),
        (client_ids[2], "Process redemption request", "2026-10-22", "high", "open", now),
        (client_ids[3], "Resolve failed SIP", "2026-10-05", "high", "open", now),
        (client_ids[5], "Call about new fund", "2026-11-16", "medium", "open", now),
    ]
    for tk in tasks:
        cur.execute(
            "INSERT INTO tasks (client_id,title,due_date,priority,status,created_at) VALUES (?,?,?,?,?,?)",
            tk,
        )


def find_clients(query):
    conn = connect()
    try:
        cur = conn.cursor()
        like = f"%{query}%"
        rows = cur.execute(
            "SELECT id, name, email, phone, city FROM clients "
            "WHERE lower(name) LIKE lower(?) OR lower(email) LIKE lower(?) OR phone LIKE ? "
            "ORDER BY name LIMIT 5",
            (like, like, like),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_client(client_id):
    conn = connect()
    try:
        cur = conn.cursor()
        row = cur.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_client_summary(client_id):
    conn = connect()
    try:
        cur = conn.cursor()
        profile = dict(
            cur.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
        )
        holdings = [
            dict(r)
            for r in cur.execute(
                "SELECT fund_name, current_value FROM holdings WHERE client_id = ?",
                (client_id,),
            ).fetchall()
        ]
        sips = [
            dict(r)
            for r in cur.execute(
                "SELECT fund_name, amount, status, failed_count FROM sips WHERE client_id = ?",
                (client_id,),
            ).fetchall()
        ]
        transactions = [
            dict(r)
            for r in cur.execute(
                "SELECT type, amount, date FROM transactions WHERE client_id = ? ORDER BY date DESC LIMIT 5",
                (client_id,),
            ).fetchall()
        ]
        interactions = [
            dict(r)
            for r in cur.execute(
                "SELECT channel, summary, created_at FROM interactions WHERE client_id = ? ORDER BY created_at DESC LIMIT 3",
                (client_id,),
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


def log_interaction(client_id, channel, summary):
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO interactions (client_id, channel, summary, created_at) VALUES (?,?,?,?)",
            (client_id, channel, summary, datetime.utcnow().isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def create_task(client_id, title, due_date, priority):
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO tasks (client_id, title, due_date, priority, status, created_at) VALUES (?,?,?,?,?,?)",
            (client_id, title, due_date, priority, "open", datetime.utcnow().isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def create_message(channel, sender, text, status, intent, urgency, client_id, summary, draft_reply, agent_seconds):
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO messages (channel, sender, text, status, intent, urgency, client_id, summary, draft_reply, agent_seconds, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (channel, sender, text, status, intent, urgency, client_id, summary, draft_reply, agent_seconds, datetime.utcnow().isoformat()),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_messages():
    conn = connect()
    try:
        cur = conn.cursor()
        rows = cur.execute(
            "SELECT * FROM messages ORDER BY created_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_message(message_id):
    conn = connect()
    try:
        cur = conn.cursor()
        row = cur.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def approve_message(message_id, review_seconds, draft_reply):
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "UPDATE messages SET status = 'approved', review_seconds = ?, draft_reply = ? WHERE id = ?",
            (review_seconds, draft_reply, message_id),
        )
        conn.commit()
    finally:
        conn.close()


def set_message_result(message_id, intent, urgency, client_id, summary, draft_reply, agent_seconds, status):
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "UPDATE messages SET intent = ?, urgency = ?, client_id = ?, summary = ?, draft_reply = ?, agent_seconds = ?, status = ? WHERE id = ?",
            (intent, urgency, client_id, summary, draft_reply, agent_seconds, status, message_id),
        )
        conn.commit()
    finally:
        conn.close()


def get_clients():
    conn = connect()
    try:
        cur = conn.cursor()
        rows = cur.execute(
            "SELECT id, name, email, phone, city, risk_profile FROM clients ORDER BY name"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_open_tasks():
    conn = connect()
    try:
        cur = conn.cursor()
        rows = cur.execute(
            "SELECT id, client_id, title, due_date, priority, status, created_at FROM tasks "
            "WHERE status = 'open' ORDER BY due_date ASC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_stats():
    conn = connect()
    try:
        cur = conn.cursor()
        processed = cur.execute(
            "SELECT COUNT(*) FROM messages WHERE status IN ('processed', 'approved')"
        ).fetchone()[0]
        avg_agent = cur.execute(
            "SELECT AVG(agent_seconds) FROM messages WHERE agent_seconds IS NOT NULL"
        ).fetchone()[0] or 0
        avg_review = cur.execute(
            "SELECT AVG(review_seconds) FROM messages WHERE review_seconds IS NOT NULL"
        ).fetchone()[0] or 0
        baseline = 13  # find_client + log_interaction + create_task + draft_reply
        total_hours_saved = cur.execute(
            "SELECT agent_seconds, review_seconds FROM messages WHERE status IN ('processed','approved')"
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
