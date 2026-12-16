"""Shared API test fixtures using an isolated in-memory SQLite database."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from agentinsure_core.database.base import Base
from agentinsure_core.database.session import get_db
from api.main import app as api_app
from crm_mock.main import app as crm_app

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestSessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def override_get_db():
    """Provide one test database session per request."""
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def prepare_database():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def api_client():
    api_app.dependency_overrides[get_db] = override_get_db
    with TestClient(api_app) as client:
        yield client
    api_app.dependency_overrides.clear()


@pytest.fixture
def crm_client():
    crm_app.dependency_overrides[get_db] = override_get_db
    with TestClient(crm_app) as client:
        yield client
    crm_app.dependency_overrides.clear()
