"""
Test setup: uses a separate database (<DB_NAME>_test) and a temporary artefacts folder,
loads the sample dataset once and trains the models once per test session.
"""
import os
import tempfile
import uuid

os.environ["DB_NAME"] = os.environ.get("TEST_DB_NAME", "stylesense_test")
os.environ["ARTIFACTS_DIR"] = tempfile.mkdtemp(prefix="stylesense-artifacts-")
os.environ.setdefault("SECRET_KEY", "test-secret")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def database():
    from scripts.setup_db import create_database, load_sample_data, reset_tables
    from ml.train import run
    create_database()
    reset_tables()
    load_sample_data()
    metrics = run(verbose=False)
    yield metrics


@pytest.fixture
def client():
    from app.main import app
    with TestClient(app) as c:
        yield c


def _login(client, email, password):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return client


@pytest.fixture
def admin(client):
    return _login(client, "admin@stylesense.dev", os.environ.get("SEED_ADMIN_PASSWORD", "Admin@12345"))


@pytest.fixture
def customer(client):
    """A brand-new customer for each test, so tests never share wishlist or history state."""
    email = f"user-{uuid.uuid4().hex[:10]}@test.dev"
    r = client.post("/api/auth/register", json={"full_name": "Test User", "email": email, "password": "Passw0rd1"})
    assert r.status_code == 201, r.text
    return client


@pytest.fixture
def db():
    from app.db import SessionLocal
    session = SessionLocal()
    yield session
    session.close()
