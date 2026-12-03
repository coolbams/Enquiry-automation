import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from enquiry_automation.database.connection import Base, get_db
from enquiry_automation.main import app, enquiry_rate_limiter, login_rate_limiter

# In-memory SQLite engine using StaticPool so all connections share the same memory DB
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(autouse=True)
def setup_database():
    """Create a fresh database schema before each test and drop it afterwards."""
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(autouse=True)
def override_session_local(monkeypatch):
    """Patch main.SessionLocal to use the test in-memory engine during tests."""
    monkeypatch.setattr("enquiry_automation.main.SessionLocal", TestingSessionLocal)


@pytest.fixture(autouse=True)
def override_admin_credentials(monkeypatch):
    """Pin admin credentials and signing secret so local .env does not break tests."""
    monkeypatch.setattr("enquiry_automation.main.ADMIN_USERNAME", "admin")
    monkeypatch.setattr("enquiry_automation.main.ADMIN_PASSWORD", "admin123")
    monkeypatch.setattr("enquiry_automation.main.SECRET_KEY", "test-secret-key")


@pytest.fixture(autouse=True)
def reset_rate_limiters():
    """Clear in-memory rate limit buckets before each test."""
    enquiry_rate_limiter.clear()
    login_rate_limiter.clear()
    yield
    enquiry_rate_limiter.clear()
    login_rate_limiter.clear()


@pytest.fixture
def db_session(setup_database):
    """Provides a fresh database session for a test."""
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db_session):
    """Provides a TestClient with get_db overridden to use the in-memory test database."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
