# Architecture

## Overview

AdvisorFlow is a FastAPI/Starlette application that helps mutual fund distributors manage client messages. An advisor pastes a client message; an LLM agent classifies it, finds the client, logs the interaction, creates a follow-up task, and drafts a reply — nothing is sent until the advisor approves it.

## Components

### Entry point
- `app/main.py` — FastAPI app, route handlers, middleware (CSRF, secure cookies), static file serving

### Authentication
- `app/auth.py` — Session tokens (HMAC-signed), password hashing (bcrypt), role-based access control, session TTL (7 days)

### Database
- `app/db.py` — SQLite connection (WAL mode, busy_timeout), schema definition, seed data, `init_db()` / `reset_db()`

### Repository layer
- `app/repos/` — Abstracts all DB access behind repository modules:
  - `accounts.py` — Account CRUD
  - `clients.py` — Client CRUD and summary
  - `api_keys.py` — API key management
  - `audit.py` — Audit log writes
  - `messages.py` — Message, interaction, and task CRUD

### AI agent
- `app/agent.py` — OpenRouter LLM agent with tool calling (find_client, get_client_summary, log_interaction, create_task, draft_reply, finish)
- `app/tools.py` — Tool implementations backed by repository functions

### Business logic
- `app/churn.py` — Rule-based churn risk scoring
- `app/security.py` — Encryption key validation, CSRF token handling

### Frontend
- `static/index.html` — Single-page UI (inbox, clients, churn risk, hours saved)

## Data flow

```
User action → UI → HTTP API → route handler → repo layer → SQLite → response → UI state
```

For AI messages:

```
Client message → OpenRouter LLM → tool calls → repo layer → draft reply → advisor approval → saved (not sent)
```

## Security boundaries

- Session cookies: HttpOnly, SameSite=lax, Secure in production
- CSRF double-submit on session-authenticated mutations
- API keys: Bearer token auth (stateless, CSRF-exempt)
- WhatsApp webhooks: HMAC signature verification
- Encryption: Fernet for API keys and sensitive fields
- Audit logging: agent actions and message/API key changes

## Deployment topology

Single-process FastAPI app served via uvicorn. SQLite database file on local filesystem. No separate database server, message queue, or cache.
