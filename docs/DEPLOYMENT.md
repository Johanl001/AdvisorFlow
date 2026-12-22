# Deployment

AdvisorFlow is a single-process FastAPI/Starlette app backed by a file-based
SQLite database. This doc covers getting it running on a free-tier host.

## Constraint: verify provider quotas

Free-tier offerings change frequently. Confirm CPU, RAM, bandwidth, disk
persistence, and whether the provider requires a credit card before deploying.
The health endpoint (`/health`) and version endpoint (`/version`) are provided
for load-balancer and monitoring checks.

## Recommended free-tier targets

| Provider | Free tier | Notes |
|----------|-----------|-------|
| **Oracle Cloud Always Free** | ARM Ampere A1 VM (up to 4 OCPUs, 24 GB RAM), persistent block storage | Best fit: full control, persistent disk for SQLite, run systemd + uvicorn behind nginx. Requires a credit card to sign up. |
| **PythonAnywhere** | Free "Beginner" account, persistent filesystem | Simplest: no credit card, native Python web app. One web app on the free tier; outbound internet restricted to an allowlist (OpenRouter may need whitelisting). |
| **Render** | Free web service | Spins down after inactivity and disk is ephemeral — not recommended if SQLite data must persist across redeploys. OK for demos only. |

**Recommended:** Oracle Cloud Always Free VM, because SQLite persistence requires a durable filesystem and Render's free disk is ephemeral.

## Prerequisites

Set these environment variables (no weak defaults; the app refuses to start with demo values):

| Variable | Required | Notes |
|----------|----------|-------|
| `SESSION_SECRET` | Yes | Strong, non-default session signing secret |
| `ENCRYPTION_KEY` | Yes | Base64-encoded 32-byte encryption key |
| `OPENROUTER_API_KEY` | Yes | OpenRouter key for agent classification |
| `OPENROUTER_MODEL` | No | Default `nvidia/nemotron-550b` |
| `OPENROUTER_BASE_URL` | No | Default `https://openrouter.ai/api/v1` |
| `ADVISORFLOW_DB` | No | SQLite path, default `advisorflow.db` |
| `APP_ENV` | No | Set to `production` to mark session cookies Secure |
| `WHATSAPP_*` | No | Only if using WhatsApp webhooks |
| `ADVISORFLOW_ALLOW_RESET` | No | Set to `1` to enable the `/api/reset` endpoint |

Generate an encryption key:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## Option 1 — Oracle Cloud Always Free VM (recommended)

1. Provision an Ampere A1 Ubuntu instance with a persistent Boot Volume (>= 50 GB).
2. SSH in and install Python 3.11 + pip:
   ```bash
   sudo apt update
   sudo apt install python3 python3-pip python3-venv nginx
   python3 -m venv /opt/advisorflow/venv
   /opt/advisorflow/venv/bin/pip install -r requirements.txt
   ```
3. Clone the repo to `/opt/advisorflow/app`, copy `.env.example` to `.env`, and fill in secrets.
4. Create a systemd service `/etc/systemd/system/advisorflow.service`:
   ```ini
   [Unit]
   Description=AdvisorFlow AI assistant
   After=network.target

   [Service]
   Type=simple
   User=ubuntu
   WorkingDirectory=/opt/advisorflow/app
   EnvironmentFile=/opt/advisorflow/app/.env
   ExecStart=/opt/advisorflow/venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
   Restart=always
   RestartSec=3

   [Install]
   WantedBy=multi-user.target
   ```
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable --now advisorflow
   ```
5. Configure nginx as a reverse proxy on port 80/443 (use Certbot for TLS):
   ```nginx
   server {
       listen 80;
       server_name YOUR_DOMAIN;
       location / { proxy_pass http://127.0.0.1:8000; proxy_set_header Host $host; }
   }
   ```
6. Open ports 80/443 in the cloud provider's security list.
7. Verify: `curl https://YOUR_DOMAIN/health` should return `{"status":"ok",...}`.

SQLite WAL mode is used by default. WAL works on persistent block storage; do not place `advisorflow.db` on a network or shared filesystem.

## Option 2 — PythonAnywhere

1. Create a free account, go to Web → Add a new web app → Manual Configuration → Python 3.11.
2. Clone the repo into `~advisorflow`, create a venv, `pip install -r requirements.txt`.
3. Set `.env` with your secrets and add the working directory to "Source code" in the web tab.
4. Set the WSGI file to import `app.main:app`.
5. Reload the web app and verify `https://YOUR_USERNAME.pythonanywhere.com/health`.

## Option 3 — Render (demo only)

1. Connect the repository, set the build command to `pip install -r requirements.txt` and start command to `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
2. Add environment variables in the Render dashboard.
3. Note: the free service spins down after ~15 minutes of inactivity and the disk is ephemeral, so SQLite data will not persist across redeploys. Use only for demos.

## Health checks

- `GET /health` — `{"status": "ok|degraded", "database": "ok|error", "version": "...", "openrouter_configured": true|false}`
- `GET /version` — `{"version": "..."}`
- `GET /metrics` — plain-text request count and latency metrics

Use `/health` for load-balancer readiness/liveness probes.

## Security

- Never commit `.env`. It is gitignored.
- Set `APP_ENV=production` so session cookies get the Secure flag.
- Keep `SESSION_SECRET` and `ENCRYPTION_KEY` out of logs and version control.
- The app listens on `127.0.0.1` behind nginx in the VM option; expose only via HTTPS.

## Limitations

- SQLite is file-based: persistence depends on the platform's filesystem behavior. Single writer at a time (WAL + busy_timeout helps concurrency).
- No multi-instance scaling without replacing SQLite with a client/server database.
- Agent classification requires `OPENROUTER_API_KEY`; without it, messages return a configuration error.

## First deploy checklist

- [ ] Provision host and install Python 3.11 + deps
- [ ] Create `.env` with `SESSION_SECRET`, `ENCRYPTION_KEY`, `OPENROUTER_API_KEY`
- [ ] Set `APP_ENV=production`
- [ ] Run behind a reverse proxy with TLS
- [ ] Verify `/health` returns `"status": "ok"`
- [ ] Confirm `advisorflow.db` is on persistent storage (not ephemeral)
