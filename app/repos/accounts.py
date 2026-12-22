from app import db


def get_account(account_id: int):
    conn = db.connect()
    try:
        cur = conn.cursor()
        row = cur.execute(
            "SELECT id, name, email, role FROM accounts WHERE id = ?", (account_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_account_by_email(email: str):
    conn = db.connect()
    try:
        cur = conn.cursor()
        row = cur.execute(
            "SELECT id, name, email, password_hash, role FROM accounts WHERE email = ?",
            (email.lower(),),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_any_account_id() -> int | None:
    conn = db.connect()
    try:
        cur = conn.cursor()
        row = cur.execute("SELECT id FROM accounts ORDER BY id LIMIT 1").fetchone()
        return row["id"] if row else None
    finally:
        conn.close()


def create_account(name: str, email: str, password_hash: str, role: str, created_at: str):
    conn = db.connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO accounts (name, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
            (name, email.lower(), password_hash, role, created_at),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()
