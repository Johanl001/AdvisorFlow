# Development

## Local setup

```bash
pip install -r requirements.txt
cp .env.example .env
# edit .env with your OpenRouter API key and other secrets
uvicorn app.main:app --reload
```

Open `http://localhost:8000`.

## Required environment variables

| Variable | Description |
|----------|-------------|
| `OPENROUTER_API_KEY` | OpenRouter API key (required for agent classification) |
| `OPENROUTER_MODEL` | OpenRouter model (default: `nvidia/nemotron-550b`) |
| `SESSION_SECRET` | Secret for signing session tokens (required, no default) |
| `ENCRYPTION_KEY` | Base64-encoded 32-byte encryption key (required, no default) |
| `WHATSAPP_VERIFY_TOKEN` | WhatsApp webhook verify token |
| `WHATSAPP_APP_SECRET` | WhatsApp webhook HMAC secret |
| `WHATSAPP_ACCOUNT_EMAIL` | WhatsApp business account email |
| `ADVISORFLOW_DB` | SQLite database path (default: `advisorflow.db`) |

## Code quality

```bash
# Lint
ruff check app/ tests/

# Auto-fix lint issues
ruff check --fix app/ tests/

# Compile check
python -m py_compile app/*.py app/repos/*.py tests/*.py
```

## Tests

```bash
pytest
```

**BLOCKED:** `bcrypt` is not installed and there is no PyPI/SSL access in this environment. Test suite cannot run until this is resolved (see `docs/FINDINGS_REGISTER.md`, finding B-010).

## Repository layer

All database access goes through `app/repos/`. Do not query SQLite directly from route handlers or business logic. Add new repository functions to the appropriate module in `app/repos/`.
