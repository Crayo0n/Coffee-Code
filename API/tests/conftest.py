import os
import tempfile

import pytest
from fastapi.testclient import TestClient

_TEMP_DIR = tempfile.TemporaryDirectory()
TEST_DB_PATH = os.path.join(_TEMP_DIR.name, "test_coffeecode.db")

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["SECRET_KEY"] = "test-jwt-secret-key-for-coffeecode-pytest"
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "60"
os.environ["AUTO_SEED"] = "true"

from app.data.database import Base, engine  # noqa: E402
from app.data.seed import seed_database  # noqa: E402
from app.main import app  # noqa: E402
from app.rate_limit import authentication_rate_limiter  # noqa: E402


@pytest.fixture(autouse=True)
def reset_database():
    authentication_rate_limiter.clear_all()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    seed_database()
    yield
    authentication_rate_limiter.clear_all()


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def login_headers(client):
    def _login(email: str, password: str = "123"):
        res = client.post(
            "/api/auth/login-json",
            json={"username": email, "password": password},
        )
        assert res.status_code == 200, f"Login failed for {email}: {res.text}"
        token = res.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _login
