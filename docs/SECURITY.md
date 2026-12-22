# Security

## Authentication

- Session tokens are HMAC-signed (`account_id:timestamp:signature`) using `SESSION_SECRET`
- Session TTL: 7 days
- Passwords hashed with bcrypt
- `SESSION_SECRET` and `ENCRYPTION_KEY` are required at startup; app refuses to start with missing or demo values
- Role-based access control: owner, admin, agent, viewer

## Session cookies

- `session` cookie: HttpOnly, SameSite=lax, Secure flag set in production
- `csrf_token` cookie: deleted on logout along with session cookie

## CSRF protection

- Double-submit token pattern for session-authenticated mutation endpoints (POST/PUT/DELETE)
- Exempts: stateless API-key calls (Authorization: Bearer), WhatsApp webhooks (HMAC-verified), safe methods (GET/HEAD/OPTIONS)
- Exempt paths: `/api/auth/login`, `/api/auth/register`, `/webhooks/whatsapp`

## Encryption

- Fernet symmetric encryption for API keys and sensitive fields
- `ENCRYPTION_KEY` must be a valid base64-encoded 32-byte key; invalid key material raises `ValueError` (no silent fallback)

## Webhooks

- WhatsApp webhooks verified via HMAC signature using `WHATSAPP_APP_SECRET`

## Audit logging

- Agent actions (`agent_finish`) logged with account, intent, urgency, status, and agent seconds
- Message and API key actions audited where applicable

## Secrets management

- All secrets provided via environment variables (see `.env.example`)
- No secrets committed to the repository
- No secret values logged or exposed in error responses

## Known limitations

- `bcrypt` not installed in this environment; password hashing cannot be verified at runtime (see `docs/FINDINGS_REGISTER.md`, finding B-010)
- Agent requires `OPENROUTER_API_KEY`; without it, classification returns a configuration error
