import json
import os
import shutil
import sys
import tempfile

from app import agent, db, auth
from app.config import OPENROUTER_API_KEY


def main():
    if not OPENROUTER_API_KEY:
        print("OPENROUTER_API_KEY is not set. Set it and re-run to evaluate.")
        return 0

    cases = json.load(open(os.path.join("eval", "cases.json")))

    # Run against a throwaway copy of the database so the real DB is untouched.
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False).name
    os.environ["ADVISORFLOW_DB"] = tmp
    from app import db
    db.init_db()

    # Create a demo account for the eval run.
    import bcrypt
    conn = db.connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO accounts (name, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
            ("Eval Account", "eval@demo.local", bcrypt.hashpw(b"password", bcrypt.gensalt()).decode(), "owner", "2026-12-07T00:00:00"),
        )
        eval_account_id = cur.lastrowid
        conn.commit()
    finally:
        conn.close()

    client_correct = 0
    intent_correct = 0
    failures = []

    for case in cases:
        result = agent.run_agent(
            eval_account_id, case.get("channel", "whatsapp"), case.get("sender", "Eval"), case["text"]
        )
        client_ok = result["client_id"] == case["expected_client_id"]
        intent_ok = result["intent"] == case["expected_intent"]
        if client_ok:
            client_correct += 1
        if intent_ok:
            intent_correct += 1
        if not client_ok or not intent_ok:
            failures.append({
                "text": case["text"],
                "expected_client_id": case["expected_client_id"],
                "got_client_id": result["client_id"],
                "expected_intent": case["expected_intent"],
                "got_intent": result["intent"],
                "summary": result.get("summary", ""),
            })

    n = len(cases)
    print(f"Client-match accuracy: {client_correct}/{n} = {client_correct / n * 100:.0f}%")
    print(f"Intent accuracy:       {intent_correct}/{n} = {intent_correct / n * 100:.0f}%")
    if failures:
        print("\nFailures:")
        for f in failures:
            print(f" - {f['text']!r}")
            print(f"    client: expected {f['expected_client_id']} got {f['got_client_id']} | "
                  f"intent: expected {f['expected_intent']} got {f['got_intent']} | "
                  f"summary: {f['summary']}")
    try:
        os.unlink(tmp)
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
