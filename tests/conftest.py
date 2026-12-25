import os
import tempfile
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

# Never run the suite against an existing local or production database.
_temp_dir = tempfile.TemporaryDirectory(prefix="cyber_tracker_tests_", ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = "sqlite:///" + (Path(_temp_dir.name) / "test.db").as_posix()
os.environ["JWT_SECRET_KEY"] = "test-only-secret-value-with-at-least-32-bytes"
os.environ["APP_ENV"] = "development"
command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(scope="session")
def legacy_admin_token():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    response = client.post("/api/v1/auth/register", json={"email": "legacy-tests@example.test", "password": "test-password-123", "organization_name": "Legacy tests"})
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


@pytest.fixture(autouse=True)
def legacy_test_auth(request, legacy_admin_token):
    # Existing regression tests used a module-level client before auth existed.
    if request.module.__name__.split(".")[-1] in {"test_controls", "test_demo_flow", "test_evidence", "test_findings", "test_operational_modules"}:
        request.module.client.headers["Authorization"] = f"Bearer {legacy_admin_token}"


def pytest_sessionfinish(session, exitstatus):
    from app.db.session import engine
    engine.dispose()
    _temp_dir.cleanup()
