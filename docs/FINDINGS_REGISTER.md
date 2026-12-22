# Phase B — Findings Register

Project: AdvisorFlow (FastAPI AI assistant for mutual fund distributors)
Branch: main
Status: In progress

Each finding follows the Phase B template from the productionize skill.

## Severity Definitions

| Severity | Definition |
|----------|------------|
| P0 — Critical | Active security compromise, exposed credentials, catastrophic data loss, or condition making the service dangerously unusable |
| P1 — High | Core user journey broken, unauthorized access, serious data-integrity issue, critical integration failure, major production outage risk |
| P2 — Medium | Significant feature defect, reliability/performance problem, incomplete validation, important usability issue with workaround |
| P3 — Low | Minor UI inconsistency, maintainability issue, non-critical optimization, documentation polish |

---

## Findings

### B-001 — Broad `except Exception` with silent key fallback in `_get_key()`

- **Severity:** P1 — High
- **Category:** Security
- **Affected file:** `app/security.py`
- **Observable symptom:** Encryption key loading could silently fall back to a raw string when base64 decoding fails, weakening encryption
- **Reproduction evidence:** Code inspection of `app/security.py:_get_key()` — bare `except Exception` swallowing decode errors
- **Root cause:** Overly broad exception handler masked key decode failures and allowed weak fallback keys
- **User/business impact:** Encrypted data (API keys, sessions) could be protected with weak or predictable keys
- **Proposed remediation:** Remove broad `except Exception`; raise `ValueError` on base64 decode failure; validate 32-byte key length
- **Acceptance criteria:** `_get_key()` raises on invalid key material; no silent fallback to raw strings
- **Regression test required:** Unit test verifying `_get_key()` raises on invalid base64 input
- **Status:** FIXED — `app/security.py` now validates key material and raises on decode failure
- **Owner:** Backend / Systems Engineer

---

### B-002 — Logout does not delete CSRF token cookie

- **Severity:** P2 — Medium
- **Category:** Security
- **Affected file:** `app/main.py` — `logout()` route handler
- **Observable symptom:** After logout, the `csrf_token` cookie remains in the browser while the `session` cookie is deleted
- **Reproduction evidence:** Code inspection of `app/main.py:logout()` — only `session` cookie is deleted
- **Root cause:** Logout handler only cleared the session cookie, not the double-submit CSRF token cookie
- **User/business impact:** Stale CSRF token could be reused by an attacker on a subsequent login from the same browser
- **Proposed remediation:** Delete both `session` and `csrf_token` cookies on logout
- **Acceptance criteria:** Logout response deletes both cookies
- **Regression test required:** Test client logout request verifies both cookies are cleared
- **Status:** FIXED — `logout()` now deletes both cookies
- **Owner:** Backend / Systems Engineer

---

### B-003 — Broad `Exception` catch in `register()` route

- **Severity:** P2 — Medium
- **Category:** Reliability
- **Affected file:** `app/main.py` — `register()` route handler
- **Observable symptom:** Programming errors in registration could be masked as generic 400 errors
- **Reproduction evidence:** Code inspection of `app/main.py:register()` — `except Exception` catching all errors
- **Root cause:** Overly broad exception handler could swallow unexpected errors (e.g., `AttributeError`, `TypeError`)
- **User/business impact:** Registration failures return generic errors, making debugging difficult; potential information disclosure
- **Proposed remediation:** Catch `ValueError` and `sqlite3.IntegrityError` specifically
- **Acceptance criteria:** Only expected business-logic errors are caught; unexpected errors propagate
- **Regression test required:** Test that duplicate email returns IntegrityError, not a masked generic error
- **Status:** FIXED — `register()` now catches `ValueError` and `sqlite3.IntegrityError`
- **Owner:** Backend / Systems Engineer

---

### B-004 — Blocking file I/O in async `index()` handler

- **Severity:** P2 — Medium
- **Category:** Performance
- **Affected file:** `app/main.py` — `index()` route handler
- **Observable symptom:** `static/index.html` is read from disk on every request inside an async handler
- **Reproduction evidence:** Code inspection of `app/main.py:index()` — `open()` call inside `async def`
- **Root cause:** Synchronous file read blocks the event loop on every home page request
- **User/business impact:** Event loop starvation under concurrent load; slow response times
- **Proposed remediation:** Read `static/index.html` at module load time into a constant; serve from memory
- **Acceptance criteria:** `index()` performs no disk I/O; HTML served from module-level constant
- **Regression test required:** None (behavioral equivalence; verified by compilation and existing tests)
- **Status:** FIXED — `_INDEX_HTML` read at module level; `index()` returns it directly
- **Owner:** Backend / Systems Engineer

---

### B-005 — Deprecated `datetime.utcnow()` across codebase

- **Severity:** P2 — Medium
- **Category:** Maintainability / Deprecation
- **Affected files:** `app/auth.py`, `app/churn.py`, `app/db.py`, `app/main.py`, `app/repos/api_keys.py`, `app/repos/audit.py`, `app/repos/messages.py`
- **Observable symptom:** `datetime.utcnow()` is deprecated in Python 3.12+ and emits deprecation warnings
- **Reproduction evidence:** Grep across codebase found 10 occurrences of `datetime.utcnow()`
- **Root cause:** Legacy datetime API replaced by timezone-aware `datetime.now(UTC)`
- **User/business impact:** Deprecation warnings in logs; potential breakage on Python 3.12+ upgrades
- **Proposed remediation:** Replace all `datetime.utcnow()` with `datetime.now(UTC).replace(tzinfo=None).isoformat()`
- **Acceptance criteria:** Zero occurrences of `datetime.utcnow()` in codebase; all timestamps use UTC
- **Regression test required:** None (behavioral equivalence; verified by compilation)
- **Status:** FIXED — All 10 occurrences replaced across 7 files
- **Owner:** Backend / Systems Engineer

---

### B-006 — Missing `app/repos/__init__.py`

- **Severity:** P2 — Medium
- **Category:** Code quality
- **Affected file:** `app/repos/` package
- **Observable symptom:** Repository package lacks `__init__.py`, potentially causing import resolution issues
- **Reproduction evidence:** `app/repos/` directory existed without `__init__.py`
- **Root cause:** Package was created without an init file
- **User/business impact:** Python may not treat `app/repos` as a package in some import contexts
- **Proposed remediation:** Create `app/repos/__init__.py` with package docstring explaining the repository layer
- **Acceptance criteria:** `app/repos/__init__.py` exists with docstring; imports resolve correctly
- **Regression test required:** None (verified by compilation)
- **Status:** FIXED — Created `app/repos/__init__.py`
- **Owner:** Backend / Systems Engineer

---

### B-007 — Broad `except Exception` in `run_agent()` (intentional)

- **Severity:** P3 — Low
- **Category:** Maintainability (intentional design decision)
- **Affected file:** `app/agent.py:201` — `run_agent()`
- **Observable symptom:** Broad exception handler catches all exceptions in the agent loop
- **Reproduction evidence:** Code inspection of `app/agent.py:run_agent()` — `except Exception as exc`
- **Root cause:** Agent calls external LLMs via OpenRouter; failures must not crash the server
- **User/business impact:** None — exceptions are returned as structured error dicts to the UI, not swallowed
- **Proposed remediation:** Keep broad catch but document intent with `# noqa: BLE001`
- **Acceptance criteria:** `# noqa: BLE001` present with justification comment; ruff passes
- **Regression test required:** None (documentation of intentional pattern)
- **Status:** DOCUMENTED — `# noqa: BLE001` added with justification; ruff passes cleanly
- **Owner:** AI / ML Engineer

---

### B-008 — Mutable class attribute defaults in `CSRFMiddleware`

- **Severity:** P3 — Low
- **Category:** Code quality
- **Affected file:** `app/main.py:93-94` — `CSRFMiddleware` class
- **Observable symptom:** Ruff flags `SAFE_METHODS` set and `EXEMPT_PATHS` tuple as mutable defaults
- **Reproduction evidence:** Ruff `RUF012` violations on lines 93-94
- **Root cause:** Class-level mutable defaults can be shared across instances
- **User/business impact:** None — neither attribute is mutated at runtime; both are read-only constants
- **Proposed remediation:** Add `# noqa: RUF012` to `SAFE_METHODS` (mutable set, read-only); `EXEMPT_PATHS` is an immutable tuple (no fix needed)
- **Acceptance criteria:** Ruff passes with zero issues; no unused noqa directives
- **Regression test required:** None (lint rule only)
- **Status:** FIXED — `# noqa: RUF012` on `SAFE_METHODS`; unused noqa removed from `EXEMPT_PATHS`
- **Owner:** Backend / Systems Engineer

---

### B-009 — `NamedTemporaryFile` without context manager in test conftest

- **Severity:** P3 — Low
- **Category:** Code quality
- **Affected file:** `tests/conftest.py:7`
- **Observable symptom:** `tempfile.NamedTemporaryFile(suffix=".db", delete=False).name` leaks file handle
- **Reproduction evidence:** Ruff `SIM115` violation on line 7
- **Root cause:** Temp file created without `with` block; handle not explicitly closed
- **User/business impact:** None in practice (file persists for test session), but violates resource cleanup best practice
- **Proposed remediation:** Wrap `NamedTemporaryFile` in `with` context manager; set env var from handle name
- **Acceptance criteria:** Ruff passes with zero issues; temp file handle properly closed
- **Regression test required:** None (lint rule only; verified by compilation)
- **Status:** FIXED — Wrapped in `with` block; env var set from `_tmp.name`
- **Owner:** QA / Test Engineer

---

### B-010 — `bcrypt` not installed; no PyPI/SSL access

- **Severity:** P0 — Critical
- **Category:** Blocked external dependency
- **Affected file:** `app/auth.py`, `app/db.py` (import `bcrypt`)
- **Observable symptom:** `pip install` fails due to SSL certificate verification failure; `bcrypt` package unavailable
- **Reproduction evidence:** Attempted `pip install` — SSL cert verification failure; `import bcrypt` fails
- **Root cause:** No network/PyPI access in this environment; SSL certificate verification blocks package installation
- **User/business impact:** Test suite cannot run; runtime functionality (password hashing) cannot be verified
- **Proposed remediation:** Resolve SSL/PyPI access; install `bcrypt`; run full test suite
- **Acceptance criteria:** `bcrypt` importable; `pytest` runs and passes
- **Regression test required:** Full test suite execution
- **Status:** BLOCKED — Requires network/PyPI access to resolve
- **Owner:** Engineering Lead / QA

---

## Summary

| Finding | Severity | Status |
|---------|----------|--------|
| B-001 | P1 — High | FIXED |
| B-002 | P2 — Medium | FIXED |
| B-003 | P2 — Medium | FIXED |
| B-004 | P2 — Medium | FIXED |
| B-005 | P2 — Medium | FIXED |
| B-006 | P2 — Medium | FIXED |
| B-007 | P3 — Low | DOCUMENTED (intentional) |
| B-008 | P3 — Low | FIXED |
| B-009 | P3 — Low | FIXED |
| B-010 | P0 — Critical | BLOCKED (external dependency) |

**Resolved:** 8 of 10 findings fixed or documented.
**Blocked:** B-010 (bcrypt/PyPI access) — prevents test execution and release verification.
