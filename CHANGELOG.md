# Changelog

## Unreleased

### Fixed
- **Security:** Removed broad `except Exception` silent key fallback in `_get_key()`; encryption key now validated (32-byte length, base64 decode) with `ValueError` on failure
- **Security:** Logout now deletes both `session` and `csrf_token` cookies
- **Reliability:** `register()` route catches `ValueError` and `sqlite3.IntegrityError` instead of broad `Exception`
- **Performance:** `index()` handler reads `static/index.html` at module level into `_INDEX_HTML` constant (no blocking I/O in async handler)
- **Maintainability:** Replaced all `datetime.utcnow()` calls with `datetime.now(UTC).replace(tzinfo=None)` across 7 files (Python 3.12 deprecation fix)
- **Code quality:** Created missing `app/repos/__init__.py` package init
- **Code quality:** Wrapped `NamedTemporaryFile` in `with` context manager in `tests/conftest.py` (SIM115 fix)
- **Lint:** Zero ruff issues across `app/` and `tests/`

### Documented
- Added `docs/FINDINGS_REGISTER.md` — Phase B findings register (10 findings: 8 resolved, 1 documented as intentional, 1 blocked)
- Added `docs/ARCHITECTURE.md` — system components and data flow
- Added `docs/SECURITY.md` — auth, CSRF, cookies, encryption, secrets, audit logging
- Added `docs/DEVELOPMENT.md` — local setup, env vars, code quality commands
- Added `docs/TESTING.md` — test layers, blocker notes, regression test guidance
- Updated `README.md` — technology stack, database setup, quality gates, deployment, security, known limitations

### Blocked
- `bcrypt` not installed; no PyPI/SSL access — test suite cannot run (finding B-010)

## 0.1.0 — Initial release

Initial commit: AdvisorFlow AI assistant for mutual fund distributors.
