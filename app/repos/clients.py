from app import db


def find_clients(account_id, query):
    conn = db.connect()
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
    conn = db.connect()
    try:
        cur = conn.cursor()
        row = cur.execute(
            "SELECT * FROM clients WHERE id = ? AND account_id = ?", (client_id, account_id)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_client_summary(account_id, client_id):
    conn = db.connect()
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


def get_client_by_phone(account_id, phone):
    conn = db.connect()
    try:
        cur = conn.cursor()
        row = cur.execute(
            "SELECT id FROM clients WHERE account_id = ? AND phone = ?",
            (account_id, phone),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def create_client(account_id, name, email, phone, city, risk_profile, joined_on):
    conn = db.connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO clients (account_id, name, email, phone, city, risk_profile, joined_on) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (account_id, name, email, phone, city, risk_profile, joined_on),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_clients(account_id):
    conn = db.connect()
    try:
        cur = conn.cursor()
        rows = cur.execute(
            "SELECT id, name, email, phone, city, risk_profile FROM clients WHERE account_id = ? ORDER BY name",
            (account_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
