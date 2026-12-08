import os

os.environ.setdefault("SECRET_KEY", "test-only-secret-key-that-is-long-enough")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
os.environ.setdefault("DATABASE_PATH", ":memory:")

import pytest
from fastapi.testclient import TestClient

from api.database import get_database, reset_database
from api.main import app


@pytest.fixture
def client(tmp_path):
    database = reset_database(str(tmp_path / "auth.json"))
    app.dependency_overrides[get_database] = lambda: database
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    database.close()
