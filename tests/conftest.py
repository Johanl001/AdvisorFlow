import os
import tempfile

import pytest
from starlette.testclient import TestClient

os.environ["ADVISORFLOW_DB"] = tempfile.NamedTemporaryFile(suffix=".db", delete=False).name

from app.main import app  # noqa: E402


@pytest.fixture
def client():
    from app import db
    db.reset_db()
    return TestClient(app)
