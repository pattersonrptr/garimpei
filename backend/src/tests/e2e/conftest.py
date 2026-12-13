"""
E2E Test Configuration

Provides fixtures for end-to-end testing with:
- Test database setup (SQLite in-memory)
- FastAPI TestClient
- Authentication helpers
- Sample data creation
"""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.app.accounts.adapters.passwords import hash_password

# Disable file logging for tests
os.environ["ENABLE_FILE_LOGGING"] = "false"

# Import models first so they register with Base.metadata before create_all()
from src.app.accounts.persistence.models import User  # noqa: F401
from src.app.alerts.persistence.models import (
    NotificationLog as NotificationLogModel,  # noqa: F401
)
from src.app.alerts.persistence.models import (
    PriceAlert as PriceAlertModel,  # noqa: F401
)
from src.app.alerts.persistence.models import (  # noqa: F401
    price_alert_source_website,
)
from src.app.billing.persistence.models import (  # noqa: F401
    Plan as PlanModel,
)
from src.app.catalog.persistence.models import (
    PriceHistory as PriceHistoryModel,  # noqa: F401
)
from src.app.catalog.persistence.models import (
    Product as ProductModel,  # noqa: F401
)

# Then import database config and app
from src.app.infrastructure.database_config import Base, get_db
from src.app.stores.persistence.models import Store as StoreModel  # noqa: F401
from src.main import app

# Password hashing context (same as in use_cases)


# ============================================================================
# DATABASE FIXTURES
# ============================================================================


@pytest.fixture(scope="function")
def test_db():
    """
    Create a fresh SQLite in-memory database for each test.

    Given: A test requiring database access
    When: Test is executed
    Then: Provides isolated database session with clean state

    Note: The User model import above is critical - it registers the model
    with SQLAlchemy's Base.metadata before create_all() is called.
    """
    # Ensure all models are imported to register with Base.metadata
    from src.app.accounts.persistence.models import User  # noqa: F401
    from src.app.catalog.persistence.models import (  # noqa: F401
        Product as ProductModel,
    )
    from src.app.stores.persistence.models import Store as StoreModel  # noqa: F401

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={
            "check_same_thread": False
        },  # Allow SQLite to work with FastAPI's async
        poolclass=StaticPool,  # CRITICAL: Use StaticPool to maintain single connection for in-memory DB
    )

    Base.metadata.create_all(engine)
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
        expire_on_commit=False,  # Don't expire objects after commit, avoiding extra queries
    )
    session = TestingSessionLocal()

    yield session

    session.close()
    engine.dispose()


@pytest.fixture(scope="function")
def client(test_db):
    """
    FastAPI TestClient with overridden database dependency.

    Given: A test requiring HTTP requests
    When: Test is executed
    Then: Provides TestClient with isolated test database
    """

    def override_get_db():
        try:
            yield test_db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


# ============================================================================
# TEST DATA FIXTURES
# ============================================================================


@pytest.fixture(scope="function")
def sample_user(test_db):
    """
    Create a sample user in the database.

    Credentials:
        username: testuser
        email: test@example.com
        password: Test@1234
        is_superuser: False
    """
    user = User(
        username="testuser",
        email="test@example.com",
        hashed_password=hash_password("Test@1234"),
        is_superuser=False,
        is_active=True,
    )
    test_db.add(user)
    test_db.commit()
    test_db.refresh(user)
    return user


@pytest.fixture(scope="function")
def sample_superuser(test_db):
    """
    Create a sample superuser in the database.

    Credentials:
        username: admin
        email: admin@example.com
        password: Admin@1234
        is_superuser: True
    """
    user = User(
        username="admin",
        email="admin@example.com",
        hashed_password=hash_password("Admin@1234"),
        is_superuser=True,
        is_active=True,
    )
    test_db.add(user)
    test_db.commit()
    test_db.refresh(user)
    return user


# ============================================================================
# AUTHENTICATION FIXTURES
# ============================================================================


@pytest.fixture(scope="function")
def user_token(client, sample_user):
    """
    Get authentication token for regular user.

    Returns:
        str: Bearer token for testuser
    """
    response = client.post(
        "/auth/login", data={"username": "testuser", "password": "Test@1234"}
    )
    assert response.status_code == 200
    token = response.json()["data"]["attributes"]["access_token"]
    return token


@pytest.fixture(scope="function")
def superuser_token(client, sample_superuser):
    """
    Get authentication token for superuser.

    Returns:
        str: Bearer token for admin
    """
    response = client.post(
        "/auth/login", data={"username": "admin", "password": "Admin@1234"}
    )
    assert response.status_code == 200
    token = response.json()["data"]["attributes"]["access_token"]
    return token


@pytest.fixture(scope="function")
def auth_headers(user_token):
    """
    Get authorization headers with user token.

    Returns:
        dict: Headers with Authorization: Bearer <token>
    """
    return {"Authorization": f"Bearer {user_token}"}


@pytest.fixture(scope="function")
def superuser_auth_headers(superuser_token):
    """
    Get authorization headers with superuser token.

    Returns:
        dict: Headers with Authorization: Bearer <token>
    """
    return {"Authorization": f"Bearer {superuser_token}"}


# ============================================================================
# PRODUCT-RELATED FIXTURES
# ============================================================================


@pytest.fixture(scope="function")
def sample_staff_user(test_db):
    """
    Create a staff (non-superuser) user in the database.

    Credentials:
        username: staffuser
        email: staff@example.com
        password: Staff@1234
        is_staff: True
        is_superuser: False
    """
    user = User(
        username="staffuser",
        email="staff@example.com",
        hashed_password=hash_password("Staff@1234"),
        is_superuser=False,
        is_staff=True,
        is_active=True,
    )
    test_db.add(user)
    test_db.commit()
    test_db.refresh(user)
    return user


@pytest.fixture(scope="function")
def staff_token(client, sample_staff_user):
    """
    Get authentication token for staff user.

    Returns:
        str: Bearer token for staffuser
    """
    response = client.post(
        "/auth/login", data={"username": "staffuser", "password": "Staff@1234"}
    )
    assert response.status_code == 200
    token = response.json()["data"]["attributes"]["access_token"]
    return token


@pytest.fixture(scope="function")
def staff_auth_headers(staff_token):
    """
    Get authorization headers with staff token.

    Returns:
        dict: Headers with Authorization: Bearer <token>
    """
    return {"Authorization": f"Bearer {staff_token}"}


@pytest.fixture(scope="function")
def sample_store(test_db):
    """
    Create a sample source website in the database (required FK for products).

    Returns:
        StoreModel: Persisted SourceWebsite instance
    """
    website = StoreModel(
        name="Test Website",
        base_url="https://test.example.com",
        is_active=True,
    )
    test_db.add(website)
    test_db.commit()
    test_db.refresh(website)
    return website


@pytest.fixture(scope="function")
def sample_product(test_db, sample_store):
    """
    Create a sample product in the database.

    Returns:
        ProductModel: Persisted Product instance
    """
    from src.app.catalog.entities import ProductCondition

    product = ProductModel(
        url="https://test.example.com/product/123",
        title="Test Product",
        source_product_code="test-123",
        description="A test product description",
        condition=ProductCondition.NEW,
        is_available=True,
        source_website_id=sample_store.id,
    )
    test_db.add(product)
    test_db.commit()
    test_db.refresh(product)
    return product


# ============================================================================
# ALERTS WITHOUT A BOOK (old keyword alerts; the API still refuses to edit one)
# ============================================================================


@pytest.fixture(scope="function")
def add_keyword_alert(test_db):
    """Adds an alert without a book, as POST /price-alerts/ made them before
    6g-2 (keyword alerts; 6g-6 deleted the real ones). Tests use it for the
    rules that hold for any alert and for the refusal to edit one.

    ``add_keyword_alert(user_id, search_term, store_ids, ...)`` returns the
    alert as the API shows it (the JSON:API ``data``).
    """
    from src.app.alerts.entities import PriceAlert as PriceAlertEntity
    from src.app.alerts.http.price_alert_presenter import PriceAlertPresenter
    from src.app.alerts.persistence.repositories import PriceAlertRepository

    def add(
        user_id,
        search_term,
        source_website_ids,
        max_price=100.0,
        frequency_minutes=60,
        is_active=True,
    ) -> dict:
        alert = PriceAlertRepository(test_db).create(
            PriceAlertEntity(
                search_term=search_term,
                max_price=max_price,
                is_active=is_active,
                frequency_minutes=frequency_minutes,
                user_id=user_id,
                source_website_ids=list(source_website_ids),
            )
        )
        response = PriceAlertPresenter.handle_success(alert)
        return response.model_dump(mode="json", by_alias=True)["data"]

    return add
