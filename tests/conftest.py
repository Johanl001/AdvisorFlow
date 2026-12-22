import os
import tempfile

import pytest
from starlette.testclient import TestClient

with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as _tmp:
    os.environ["ADVISORFLOW_DB"] = _tmp.name
os.environ.setdefault("SESSION_SECRET", "test-secret-do-not-use-in-production")
os.environ.setdefault("ENCRYPTION_KEY", "test-encryption-key-do-not-use-in-prod")

from app.main import app


@pytest.fixture
def client():
    from app import db
    db.reset_db()
    return TestClient(app)
