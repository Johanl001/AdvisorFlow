# AdvisorFlow

AI assistant for mutual fund distributors. Processes inbound client messages (WhatsApp, email), classifies intent, drafts replies, logs interactions, creates follow-up tasks, ranks churn risk, and tracks hours saved — **nothing is sent to a client until the advisor clicks Approve**.

[![Python](https://img.shields.io/badge/Python-3.11-blue)](https://www.python.org/)
[![FastAPI/Starlette](https://img.shields.io/badge/Framework-FastAPI%20%2F%20Starlette-green)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/Database-SQLite-lightgrey)](https://www.sqlite.org/)
[![Ruff](https://img.shields.io/badge/Lint-Ruff-purple)](https://docs.astral.sh/ruff/)
[![Pytest](https://img.shields.io/badge/Tests-Pytest-blueviolet)](https://docs.pytest.org/)
[![OpenRouter](https://img.shields.io/badge/AI-OpenRouter-orange)](https://openrouter.ai/)

---

## What is AdvisorFlow?

AdvisorFlow is an AI assistant built for **mutual fund distributors and wealth advisors** (especially in India) who handle high volumes of client messages over WhatsApp and email.

Instead of manually reading, classifying, and replying to every client message, an advisor pastes the message into AdvisorFlow. The AI agent:

1. **Identifies the client** from name, email, or phone
2. **Classifies intent** (SIP change, redemption, statement request, KYC update, complaint, new lead, general query, or needs clarification)
3. **Assigns urgency** (low / medium / high)
4. **Logs the interaction** in the client's history
5. **Creates a follow-up task** with a sensible due date
6. **Drafts a reply** — saved as a draft, never sent automatically
7. **Waits for the advisor to click Approve** before anything is finalized

On top of the message flow, AdvisorFlow provides:

- **Churn risk monitoring** — rule-based scoring flags at-risk clients (stopped SIPs, payment failures, large redemptions, silence, complaints)
- **Hours saved dashboard** — measures time saved vs. manual CRM work per message
- **Full audit trail** — every agent action, message change, and API key change is logged

## Who is this for?

| User | What they get |
|------|---------------|
| **Mutual fund distributors** | Faster client response, no missed messages, structured follow-ups |
| **Wealth advisory teams** | Shared inbox view, task ownership, churn risk visibility |
| **Compliance-minded firms** | Human-in-the-loop approval, audit logging, encrypted secrets, CSRF protection |
| **Operations managers** | Hours-saved metrics, baseline configuration, agent performance stats |

## Key features

| Feature | Description |
|---------|-------------|
| **Human-in-the-loop** | Draft replies are never sent until the advisor approves them |
| **Multi-channel** | WhatsApp and email channels supported |
| **Intent classification** | 8 intent types + clarification handling |
| **Client 360°** | Profile, holdings, SIPs, transactions, interactions in one view |
| **Churn risk scoring** | Rule-based risk labels (low / medium / high) with reasons |
| **Hours saved tracking** | Configurable baseline minutes vs. measured agent + review time |
| **Session auth** | HMAC-signed tokens, bcrypt password hashing, HttpOnly/Secure cookies |
| **CSRF protection** | Double-submit token on all session-authenticated mutations |
| **API keys** | Stateless Bearer token access (CSRF-exempt) |
| **Webhook security** | HMAC-signed WhatsApp webhook verification |
| **Audit logging** | Immutable log of all actions |
| **Observability** | Structured JSON logging, request IDs, per-endpoint latency metrics |

---

## How it works

### Message processing flow

```
┌─────────────┐      ┌─────────────────────────────────────────┐
│   Advisor   │─────▶│  Pastes client message into AdvisorFlow │
└─────────────┘      └─────────────────────────────────────────┘
                                                    │
                                                    ▼
┌───────────────────────────────────────────────────────────────┐
│  AI Agent (OpenRouter)                                        │
│  1. find_client  → identify the client                        │
│  2. get_summary  → load client profile, holdings, SIPs, etc. │
│  3. log_interaction → record the touchpoint                   │
│  4. create_task   → schedule follow-up with due date          │
│  5. draft_reply   → write a short, warm draft response        │
│  6. finish        → classify intent + urgency                 │
└───────────────────────────────────────────────────────────────┘
                                                    │
                                                    ▼
┌───────────────────────────────────────────────────────────────┐
│  Draft result: intent, urgency, summary, draft reply text     │
│  Status: "needs_clarification" or "processed"                 │
└───────────────────────────────────────────────────────────────┘
                                                    │
                                                    ▼
┌───────────────────────────────────────────────────────────────┐
│  Advisor reviews & edits draft, then clicks **Approve**       │
│  → Message status becomes "approved" (not sent to client)     │
└───────────────────────────────────────────────────────────────┘
```

### System context diagram

```mermaid
flowchart TD
    subgraph External
        A[Advisor / Wealth Manager]
        W[(WhatsApp / Email)]
        O[(OpenRouter LLM)]
    end

    subgraph AdvisorFlow["AdvisorFlow Application"]
        direction TB
        UI[Web UI]
        API[REST API]
        CSRF[CSRF Middleware]
        AUTH[Session Auth]
        AGENT[AI Agent]
        REPO[Repository Layer]
        DB[(SQLite Database)]
    end

    A -->|Login / Messages| UI
    UI -->|HTTP + CSRF| API
    API --> CSRF
    CSRF --> AUTH
    AUTH --> AGENT
    AGENT --> O
    AGENT --> REPO
    REPO <--> DB
    W -->|Webhook + HMAC| API
```

### Data Flow Diagram (DFD — Level 1)

```mermaid
flowchart TB
    subgraph External_Entities
        Advisor((Advisor))
        Client((Client))
        OpenRouter((OpenRouter AI))
    end

    subgraph Processes
        P1[Login & Session]
        P2[Message Intake]
        P3[AI Agent Processing]
        P4[Draft Approval]
        P5[Churn Scoring]
        P6[Hours Saved Calc]
    end

    subgraph Data_Stores
        DS1[(Accounts)]
        DS2[(Clients)]
        DS3[(Messages)]
        DS4[(Tasks)]
        DS5[(Audit Logs)]
        DS6[(API Keys)]
    end

    Advisor -->|Credentials| P1
    P1 -->|Session token| DS1
    Advisor -->|Message text| P2
    P2 -->|Sender + text| P3
    P3 -->|Client ID| DS2
    P3 -->|Intent + summary| DS3
    P3 -->|Draft| DS3
    P3 -->|Task| DS4
    P3 -->|Audit event| DS5
    P3 -->|Request| OpenRouter
    OpenRouter -->|Classification| P3
    Advisor -->|Approve draft| P4
    P4 -->|Approved status| DS3
    Advisor -->|Client list| P5
    P5 -->|Risk score| DS2
    P3 -->|Latency + count| P6
    P6 -->|Hours saved| DS1

    style External_Entities fill:#e1f5fe,stroke:#01579b
    style Processes fill:#fff3e0,stroke:#e65100
    style Data_Stores fill:#f3e5f5,stroke:#4a148c
```

### Message processing sequence

```mermaid
sequenceDiagram
    participant Advisor
    participant UI as Web UI
    participant API as REST API
    participant CSRF as CSRF Middleware
    participant Agent as AI Agent
    participant DB as SQLite
    participant OR as OpenRouter

    Advisor->>UI: Paste message + click Submit
    UI->>API: POST /api/messages (cookie + X-CSRF-Token)
    API->>CSRF: Validate double-submit token
    CSRF-->>API: Token valid
    API->>Agent: run_agent(account_id, channel, sender, text)
    Agent->>OR: classify message (tools: find_client, ...)
    OR-->>Agent: intent + urgency + summary
    Agent->>DB: log_interaction + create_task + save draft
    Agent-->>API: result {intent, urgency, summary, draft}
    API->>DB: save message row
    API-->>UI: JSON response (message_id, draft_reply, intent)
    UI->>Advisor: Show draft for review
    Advisor->>UI: Edit draft + click Approve
    UI->>API: POST /api/messages/{id}/approve (CSRF token)
    API->>DB: status = 'approved', review_seconds recorded
    API-->>UI: 200 OK
    UI->>Advisor: "Approved — not sent"
```

### Architecture diagram (layers)

```mermaid
flowchart TB
    subgraph Presentation["Presentation Layer"]
        UI[HTML + Vanilla JS UI]
    end

    subgraph API["API Layer (Starlette)"]
        Routes[Route Dispatcher]
        CSRF[CSRF Middleware]
        RateLimit[Rate Limit Middleware]
        Obs[Observability Middleware]
    end

    subgraph Business["Business Logic Layer"]
        Auth[Authentication & Sessions]
        Agent[AI Agent + Tool Calling]
        Churn[Churn Risk Scoring]
        Stats[Hours Saved Stats]
    end

    subgraph Data["Data Access Layer (Repository)"]
        RepoAcc[Accounts Repo]
        RepoCli[Clients Repo]
        RepoMsg[Messages Repo]
        RepoKey[API Keys Repo]
        RepoAudit[Audit Log Repo]
    end

    subgraph Storage["Storage Layer"]
        SQLite[(SQLite Database)]
    end

    UI --> Routes
    Routes --> CSRF
    CSRF --> RateLimit
    RateLimit --> Obs
    Obs --> Auth
    Auth --> Agent
    Agent --> Churn
    Agent --> Stats
    Agent --> RepoAcc
    Agent --> RepoCli
    Agent --> RepoMsg
    Agent --> RepoKey
    Agent --> RepoAudit
    RepoAcc --> SQLite
    RepoCli --> SQLite
    RepoMsg --> SQLite
    RepoKey --> SQLite
    RepoAudit --> SQLite

    style Presentation fill:#e3f2fd,stroke:#1565c0
    style API fill:#fff3e0,stroke:#e65100
    style Business fill:#e8f5e9,stroke:#2e7d32
    style Data fill:#f3e5f5,stroke:#7b1fa2
    style Storage fill:#ffebee,stroke:#b71c1c
```

### Security / auth flow

```mermaid
flowchart TD
    subgraph Client_Side["Client (Browser)"]
        CookieJar[Cookie Jar: session + csrf_token]
    end

    subgraph Server["AdvisorFlow Server"]
        Login[POST /api/auth/login]
        CSRFCheck[CSRF Middleware]
        Endpoint[Protected Endpoint]
    end

    Client_Side-->|POST credentials| Login
    Login-->|Set-Cookie: session, csrf_token| Client_Side
    Client_Side-->|POST + Cookie + X-CSRF-Token| Endpoint
    Endpoint-->CSRFCheck
    CSRFCheck-->|cookie == header?| Allow{Valid?}
    Allow-->|Yes| Endpoint
    Allow-->|No| 403[403 CSRF invalid]
    Endpoint-->|Bearer token| APIKey[API Key Auth]
    APIKey-->|Stateless| Endpoint

    style Login fill:#e1f5fe,stroke:#01579b
    style CSRFCheck fill:#fff3e0,stroke:#e65100
    style 403 fill:#ffebee,stroke:#b71c1c
```

---

## Data model

| Table | Purpose |
|-------|---------|
| `accounts` | Advisor organizations (id, name, email, password_hash, role) |
| `clients` | End customers (id, account_id, name, email, phone, city, risk_profile) |
| `holdings` | Client fund holdings (client_id, fund_name, current_value) |
| `sips` | Systematic investment plans (client_id, fund_name, amount, status) |
| `transactions` | Client transactions (client_id, type, amount, date) |
| `interactions` | Logged touchpoints (client_id, channel, summary, created_at) |
| `tasks` | Follow-up items (client_id, title, due_date, priority, status) |
| `messages` | Inbound/outbound messages (account_id, channel, sender, text, status, intent, draft_reply) |
| `api_keys` | Stateless Bearer tokens (account_id, key_hash, scopes) |
| `audit_logs` | Immutable action log (account_id, actor, action, target_type, target_id, details) |

---

## API reference

### Authentication

| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/api/auth/register` | POST | None | Create advisor account |
| `/api/auth/login` | POST | None | Login; sets `session` + `csrf_token` cookies |
| `/api/auth/logout` | POST | Session + CSRF | Clear session cookies |

### Messages

| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/api/messages` | GET | Session | List messages for account |
| `/api/messages` | POST | Session + CSRF | Submit client message to agent |
| `/api/messages/{id}/approve` | POST | Session + CSRF | Approve draft reply |

### Clients

| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/api/clients` | GET | Session | List clients with churn labels |
| `/api/clients/{id}` | GET | Session | Client 360° detail |

### Churn & stats

| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/api/churn` | GET | Session | Ranked at-risk clients |
| `/api/stats` | GET | Session | Hours saved metrics |

### API keys

| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/api/api-keys` | GET | Session | List keys |
| `/api/api-keys` | POST | Session + CSRF | Create key (returns plaintext once) |
| `/api/api-keys/{id}` | DELETE | Session + CSRF | Revoke key |

### Webhooks

| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/webhooks/whatsapp` | GET | Verify token | WhatsApp webhook verification |
| `/webhooks/whatsapp` | POST | HMAC signature | Inbound WhatsApp messages |

### System

| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/health` | GET | None | Health check |
| `/version` | GET | None | Service version |
| `/metrics` | GET | None | Request latency metrics (text format) |
| `/api/reset` | POST | Session + CSRF (owner only) | Reset demo data |

---

## Setup & installation

### 1. Clone and install

```bash
git clone https://github.com/Johanl001/AdvisorFlow.git
cd AdvisorFlow
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
```

Edit `.env` and set:

| Variable | Required | Description |
|----------|----------|-------------|
| `OPENROUTER_API_KEY` | Yes | Your OpenRouter API key (powers the AI agent) |
| `OPENROUTER_MODEL` | No | Model name (default: `nvidia/nemotron-550b`) |
| `SESSION_SECRET` | Yes | Strong random string (fails fast if default) |
| `ENCRYPTION_KEY` | Yes | Base64-encoded 32-byte key (Fernet) |
| `WHATSAPP_VERIFY_TOKEN` | No | WhatsApp webhook verification token |
| `WHATSAPP_APP_SECRET` | No | WhatsApp webhook HMAC secret |
| `WHATSAPP_ACCOUNT_EMAIL` | No | Default account for webhooks |

Generate a strong encryption key:

```bash
python -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
```

### 3. Run the server

```bash
uvicorn app.main:app --reload --port 8000
```

Open `http://localhost:8000`.

### 4. Demo flow

1. Login with the pre-seeded demo account: `owner@demo.local` / `demopassword123`
2. In the **Inbox** tab, paste a client message or click a sample button
3. Click **Submit to agent** — the agent classifies intent, finds the client, and drafts a reply
4. Review and edit the draft, then click **Approve**
5. Visit **Clients**, **Churn risk**, and **Hours saved** tabs for dashboards

### Live test results (from local run)

| Check | Result |
|-------|--------|
| Login (demo account) | 200 OK |
| Submit message to agent | 200 OK (~3–26s depending on model) |
| Agent intent classification | Returns intent + urgency + summary + draft |
| Approve draft reply | 200 OK |
| Clients tab | 200 OK |
| Churn risk tab | 200 OK |
| Hours saved tab | 200 OK |
| Message list refresh | 200 OK |

**Problem it solves:** Mutual fund distributors spend 13+ minutes manually per client message (find client, log interaction, create task, draft reply). AdvisorFlow reduces that to agent processing time (~seconds) plus advisor review time (~under a minute), with human approval before anything reaches the client.

---

## Configuration

`app/config.py` holds `BASELINE_MINUTES` — the assumed manual minutes per CRM step. Replace these with times measured from your own team so the **Hours saved** tab reflects real numbers:

```python
BASELINE_MINUTES = 13  # find_client + log_interaction + create_task + draft_reply
```

---

## Security

AdvisorFlow is built for real businesses handling client data:

- **Session auth** — HMAC-signed session tokens; `SESSION_SECRET` is required and rejected if set to demo values
- **Password hashing** — bcrypt
- **Cookie security** — HttpOnly, SameSite=lax, Secure flag in production
- **CSRF protection** — Double-submit token on all session-authenticated mutation endpoints (POST /api/messages, POST /api/auth/logout, POST /api/api-keys, DELETE /api/api-keys/{id})
- **API keys** — Stateless Bearer tokens (CSRF-exempt); plaintext shown only at creation, stored as SHA-256 hash
- **Webhook security** — WhatsApp inbound verified via HMAC-SHA256 signature
- **Encryption** — Fernet symmetric encryption for API keys and sensitive fields; `ENCRYPTION_KEY` required
- **Audit logging** — All agent actions, message changes, and API key changes are immutably logged
- **Input validation** — Pydantic models on all request bodies

See `docs/SECURITY.md` for the full security review.

---

## Observability

- **Structured JSON logging** — one structured record per request to stdout
- **Request IDs** — correlation ID propagated via `x-request-id` header
- **Latency metrics** — per-endpoint request count, average and max latency at `/metrics`
- **Version** — reported at `/version` and `/health`

---

## Testing & quality gates

```bash
# Lint (zero issues required)
ruff check app/ tests/

# Compile check
python -m py_compile app/*.py app/repos/*.py tests/*.py

# Tests
python -m pytest tests/ -q

# Evaluation (requires OPENROUTER_API_KEY)
python eval.py
```

The eval script runs the agent over 15 synthetic cases in `eval/cases.json` and reports client-match accuracy, intent accuracy, and a failure list.

---

## Deployment

AdvisorFlow is a single-process FastAPI app backed by SQLite. See `docs/DEPLOYMENT.md` for the full guide. Quick steps:

### Before deploying

- [ ] Test locally: login → submit message → approve → check all tabs return 200
- [ ] Set `SESSION_SECRET` (strong random string, not the default)
- [ ] Set `ENCRYPTION_KEY` (base64-encoded 32-byte key)
- [ ] Set `OPENROUTER_API_KEY` (your OpenRouter key)
- [ ] Set `APP_ENV=production` for secure session cookies
- [ ] Verify `python -m py_compile app/*.py app/repos/*.py` passes
- [ ] Never commit `.env` — it is gitignored

### Simple deploy options

| Provider | Best for | Notes |
|----------|----------|-------|
| Oracle Cloud Always Free VM | Recommended | Full control, persistent disk for SQLite, run uvicorn behind nginx |
| PythonAnywhere | Simplest free tier | No credit card needed |
| Render | Demo only | Disk is ephemeral — SQLite data won't persist |

**Quick start (Oracle Cloud VM):**
1. Provision Ubuntu VM, install Python 3.11 + pip
2. Clone repo, `pip install -r requirements.txt`
3. Copy `.env.example` to `.env`, fill in secrets
4. Run: `uvicorn app.main:app --host 127.0.0.1 --port 8000`
5. Put nginx in front with TLS (Certbot), proxy to 127.0.0.1:8000
6. Verify: `curl https://yourdomain/health` → `{"status":"ok"}`


---

## Glossary

See [GLOSSARY.md](GLOSSARY.md) for canonical domain terms (Advisor, Client, Message, Intent, Churn Risk, Approval, etc.).

---

## Contributing

1. Fork the repo
2. Create a feature branch (`git checkout -b feature/your-feature`)
3. Make changes and run `ruff check app/ tests/` + `pytest`
4. Commit with a descriptive message
5. Open a pull request

---

## License

Internal use — mutual fund distributor advisory tooling.
