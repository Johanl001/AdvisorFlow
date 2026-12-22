"""Repository layer for AdvisorFlow.

Database access is encapsulated here. Each module corresponds to a domain
aggregate and exposes functions that operate on `app.db.connect()`.
"""

from app.repos import accounts, api_keys, audit, clients, messages  # noqa: F401
