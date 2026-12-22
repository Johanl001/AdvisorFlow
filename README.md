# AdvisorFlow

AI assistant for mutual fund distributors. An advisor pastes a client message; the agent finds the client, logs the interaction, creates a follow-up task, and drafts a reply — nothing is sent until the advisor clicks Approve. Includes a rule-based churn-risk list and an hours-saved dashboard.

## Technology stack

- **Framework:** FastAPI / Starlette (Python 3.11)
- **Database:** SQLite with WAL journal mode, `busy_timeout = 30000`
- **Auth:** HMAC-signed session tokens (HttpOnly, SameSite=lax, Secure in production), bcrypt password hashing
- **Encryption:** Fernet symmetric encryption for API keys and sensitive fields
- **CSRF:** Double-submit token middleware with secure cookie handling
- **AI:** OpenRouter (OpenAI-compatible) with tool-calling agent for message classification
- **Tests:** pytest + Starlette TestClient
- **Lint:** ruff

## Setup (4 commands)

```bash
pip install -r requirements.txt
cp .env.example .env
# edit .env and paste your OpenRouter API key
uvicorn app.main:app --reload
```

Open `http://localhost:8000`.

## Demo flow

1. **Inbox:** paste a client message (or click a sample button) and submit. The agent shows the detected client, intent, urgency, summary, and a draft reply in an editable box.
2. Click **Approve**. The draft is saved but not sent; the message status becomes `approved`.
3. Paste an ambiguous "Rahul" message — it returns `needs_clarification` and creates no interaction or task.
4. **Clients:** table with churn label; click a row for holdings, SIPs, transactions, interactions.
5. **Churn risk:** ranked at-risk clients with reasons.
6. **Hours saved:** stats from `/api/stats` plus the savings formula.

## Database

SQLite database is auto-created and seeded on first run. Schema and seed data live in `app/db.py`. Repository layer in `app/repos/` abstracts all DB access.

- To reset: click "Reset demo data" in the UI, or call `POST /api/reset`
- To reseed manually: `python -c "from app import db; db.init_db()"`

## Baselines

`app/config.py` holds `BASELINE_MINUTES` (manual minutes per CRM step). Replace these with times you measured yourself, then the hours-saved tab reflects real numbers.

## Evaluation

```bash
python eval.py
```

Copies the database to a temp file, runs the agent over the 15 cases in `eval/cases.json`, and prints client-match accuracy, intent accuracy, and a failure list. Exits cleanly with a message if `OPENROUTER_API_KEY` is missing.

## Reset

Click "Reset demo data" in the UI, or call `POST /api/reset`, to re-seed the database.

## Model

Powered by OpenRouter (OpenAI-compatible). Set `OPENROUTER_API_KEY` and `OPENROUTER_MODEL` in `.env` (default `nvidia/nemotron-550b`). Synthetic data only — no real client information.

## Quality gates

```bash
# Lint
ruff check app/ tests/

# Compile check
python -m py_compile app/*.py app/repos/*.py tests/*.py

# Tests (BLOCKED: bcrypt not installed, no PyPI access in this environment)
# pytest
```

Test execution is currently **BLOCKED** — `bcrypt` is not installed and there is no PyPI/SSL access to install it. All source files compile cleanly and `ruff check` passes with zero issues.

## Deployment

Not yet deployed. See `docs/DEPLOYMENT.md` for planned deployment approach. Free-tier deployment is a constraint — verify provider quotas before deploying.

## Security

- `SESSION_SECRET` and `ENCRYPTION_KEY` are required (no weak defaults); app fails to start if missing or set to demo values
- Session cookies: HttpOnly, SameSite=lax, Secure flag in production
- CSRF double-submit protection on session-authenticated mutation endpoints
- API key endpoints authenticated via Bearer token (stateless, exempt from CSRF)
- WhatsApp webhooks verified via HMAC signature
- Audit logging for agent actions and message/API key changes
- See `docs/SECURITY.md` for full security review

## Known limitations

- `bcrypt` not installed; test suite cannot run until PyPI/SSL access is resolved (see `docs/FINDINGS_REGISTER.md`, finding B-010)
- Agent requires `OPENROUTER_API_KEY`; without it, messages return a configuration error instead of classification
- SQLite is file-based; persistence depends on the deployment platform's filesystem behavior

See `docs/FINDINGS_REGISTER.md` for the complete findings register with severity, root cause, and remediation status.

