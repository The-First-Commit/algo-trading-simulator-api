"""
Portfolio API Tests

Verifies authentication, wallet balance,
financial precision and account isolation.
"""

from decimal import Decimal

import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.db.database import Base, get_db
from app.main import app
from app.models import Asset, Holding, User, Wallet


TEST_PASSWORD = "Portfolio-test-password-2026!"


@pytest.fixture
def portfolio_environment():
    """Create an isolated database for portfolio tests."""

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    # Enable foreign key integrity checks
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, record):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)

    settings = Settings(
        _env_file=None,
        jwt_secret_key="ab" * 32,
        jwt_algorithm="HS256",
        access_token_expire_minutes=30,
    )

    def override_get_db():
        with Session(engine) as session:
            yield session

    previous_overrides = app.dependency_overrides.copy()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: settings

    try:
        with TestClient(app) as client:
            yield client, engine

    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)
        engine.dispose()


def register_and_login(client, email):
    """Register a test user and return authentication headers."""

    registration = client.post(
        "/auth/register",
        json={
            "full_name": "Portfolio Test User",
            "email": email,
            "password": TEST_PASSWORD,
        },
    )

    assert registration.status_code == 201

    login = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": TEST_PASSWORD,
        },
    )

    assert login.status_code == 200

    token = login.json()["access_token"]

    return {
        "Authorization": f"Bearer {token}"
    }


def test_new_user_portfolio(portfolio_environment):
    """Verify the initial virtual balance and empty holdings."""

    client, _ = portfolio_environment

    headers = register_and_login(
        client,
        "new-trader@example.com",
    )

    response = client.get(
        "/portfolio/summary",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert Decimal(data["cash_balance"]) == Decimal("10000")
    assert Decimal(data["invested_cost"]) == Decimal("0")
    assert data["currency"] == "USD"
    assert data["holdings_count"] == 0
    assert data["holdings"] == []
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer invalid-token"},
    ],
)
def test_unauthorized_portfolio(
    portfolio_environment,
    headers,
):
    """Reject unauthenticated portfolio requests."""

    client, _ = portfolio_environment

    response = client.get(
        "/portfolio/summary",
        headers=headers,
    )

    assert response.status_code == 401


def test_portfolio_holdings_and_account_isolation(
    portfolio_environment,
):
    """Verify actual holdings and prevent cross-account access."""

    client, engine = portfolio_environment

    first_headers = register_and_login(
        client,
        "first-trader@example.com",
    )

    second_headers = register_and_login(
        client,
        "second-trader@example.com",
    )

    # Prepare isolated portfolio test data
    with Session(engine) as session:

        user = session.scalar(
            select(User).where(
                User.email == "first-trader@example.com"
            )
        )

        wallet = session.scalar(
            select(Wallet).where(
                Wallet.user_id == user.id
            )
        )

        asset = Asset(
            symbol="BTC",
            name="Bitcoin",
            asset_type="CRYPTO",
            exchange="CRYPTO",
        )

        session.add(asset)
        session.flush()

        holding = Holding(
            wallet_id=wallet.id,
            asset_id=asset.id,
            quantity=Decimal("0.01234567"),
            cost_basis=Decimal("500.12345678"),
        )

        # Prepare a consistent wallet balance for this fixture
        wallet.balance -= Decimal("500.12345678")

        session.add(holding)
        session.commit()

    first_response = client.get(
        "/portfolio/summary",
        headers=first_headers,
    )

    assert first_response.status_code == 200

    first_data = first_response.json()

    assert first_data["holdings_count"] == 1

    assert Decimal(first_data["cash_balance"]) == (
        Decimal("9499.87654322")
    )

    assert Decimal(first_data["invested_cost"]) == (
        Decimal("500.12345678")
    )

    assert first_data["holdings"][0]["symbol"] == "BTC"

    assert Decimal(
        first_data["holdings"][0]["quantity"]
    ) == Decimal("0.01234567")

    # Verify another user cannot see the first user's assets
    second_response = client.get(
        "/portfolio/summary",
        headers=second_headers,
    )

    assert second_response.status_code == 200

    second_data = second_response.json()

    assert second_data["holdings_count"] == 0
    assert second_data["holdings"] == []

    assert Decimal(second_data["cash_balance"]) == (
        Decimal("10000")
    )

    assert first_data["wallet_id"] != second_data["wallet_id"]