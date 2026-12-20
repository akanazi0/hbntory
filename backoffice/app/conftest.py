import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-pytest-only-32b"

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.database.models import Base, Branch, User, UserRole
from app.database.session import get_db
from app.main import app

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False)


@event.listens_for(engine, "connect")
def enable_foreign_keys(connection, _):
    connection.execute("PRAGMA foreign_keys=ON")


@pytest.fixture
def db():
    Base.metadata.create_all(engine)
    session = TestingSession()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def branch(db):
    branch = Branch(name="Riyadh Branch", location="Riyadh")
    db.add(branch)
    db.commit()
    return branch


@pytest.fixture
def admin(db):
    admin = User(username="admin", password_hash=hash_password("admin123"), role=UserRole.admin)
    db.add(admin)
    db.commit()
    return admin


@pytest.fixture
def user(db, branch):
    user = User(
        username="staff",
        password_hash=hash_password("staff123"),
        role=UserRole.user,
        branch_id=branch.id,
    )
    db.add(user)
    db.commit()
    return user


@pytest.fixture
def login(client):
    def _login(username, password):
        response = client.post("/auth/login", data={"username": username, "password": password})
        return {"Authorization": f"Bearer {response.json()['access_token']}"}
    return _login


PRODUCT = {"sku": "HB-LAP-1001", "name": "Laptop", "unit_price": 799.0}


def fake_httpx_get(url, params=None, timeout=None):
    """Act like the Product API: one product, IDs matched case-insensitively."""
    request = httpx.Request("GET", url)
    if url.endswith("/products"):
        return httpx.Response(200, json={"count": 1, "results": [PRODUCT]}, request=request)
    if url.rsplit("/", 1)[1].lower() == PRODUCT["sku"].lower():
        return httpx.Response(200, json=PRODUCT, request=request)
    return httpx.Response(404, request=request)


@pytest.fixture(autouse=True)
def fake_product_api(monkeypatch):
    """Never call the real Product API in tests."""
    monkeypatch.setattr("app.stock.external_api.httpx.get", fake_httpx_get)
