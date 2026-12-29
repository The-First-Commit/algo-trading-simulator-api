"""
Registration API Tests

Verifies account creation, wallet initialization,
duplicate prevention and atomic database rollback.
"""

from decimal import Decimal

import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.database import Base, get_db
from app.main import app
from app.models import User, Wallet, Transaction
from app.core.security import verify_password


@pytest.fixture
def registration_environment():
    """
    Create an isolated temporary test database.
    """

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)

    def override_get_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            yield client, engine

    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


def registration_data(**overrides):
    """Generate reusable test registration data."""

    data = {
        "full_name": "Test Trader",
        "email": "trader@example.com",
        "password": "Test-only long password!",
    }

    data.update(overrides)

    return data


def test_successful_registration(registration_environment):

    client, engine = registration_environment

    response = client.post(
        "/auth/register",
        json=registration_data(),
    )

    assert response.status_code == 201

    body = response.json()

    assert body["user"]["email"] == "trader@example.com"

    assert Decimal(
        body["wallet"]["balance"]
    ) == Decimal("10000.00")

    assert body["wallet"]["currency"] == "USD"

    assert "password" not in body["user"]
    assert "password_hash" not in body["user"]

    with Session(engine) as session:

        user = session.scalars(select(User)).one()
        wallet = session.scalars(select(Wallet)).one()
        credit = session.scalars(select(Transaction)).one()

        # Verify that the password is securely hashed
        assert verify_password(
            registration_data()["password"],
            user.password_hash,
        )

        assert wallet.user_id == user.id
        assert credit.wallet_id == wallet.id

        assert credit.transaction_type == "INITIAL_CREDIT"
        assert credit.total_amount == wallet.balance


def test_duplicate_email_rejected(registration_environment):

    client, engine = registration_environment

    first = client.post(
        "/auth/register",
        json=registration_data(),
    )

    second = client.post(
        "/auth/register",
        json=registration_data(
            email="TRADER@example.com"
        ),
    )

    assert first.status_code == 201
    assert second.status_code == 409

    with Session(engine) as session:

        # Ensure duplicate registration creates no extra records
        for model in (User, Wallet, Transaction):

            count = session.scalar(
                select(func.count()).select_from(model)
            )

            assert count == 1


@pytest.mark.parametrize(
    "field,value",
    [
        ("full_name", " "),
        ("email", "invalid-email"),
        ("password", "short"),
        ("balance", 999999999),
    ],
)
def test_invalid_registration(
    registration_environment,
    field,
    value,
):

    client, _ = registration_environment

    response = client.post(
        "/auth/register",
        json=registration_data(
            **{field: value}
        ),
    )

    assert response.status_code == 422


def test_password_not_exposed_in_errors(
    registration_environment,
):

    client, _ = registration_environment

    password = "short-secret!"

    response = client.post(
        "/auth/register",
        json=registration_data(password=password),
    )

    assert response.status_code == 422
    assert password not in response.text


def test_registration_rolls_back_on_ledger_failure(
    registration_environment,
):

    client, engine = registration_environment

    def reject_ledger_insert(*args):
        raise IntegrityError(
            "Forced test failure",
            {},
            Exception("Test ledger insert failed"),
        )

    # Simulate a database failure during ledger creation
    event.listen(
        Transaction,
        "before_insert",
        reject_ledger_insert,
    )

    try:
        response = client.post(
            "/auth/register",
            json=registration_data(),
        )

        assert response.status_code == 503

    finally:
        event.remove(
            Transaction,
            "before_insert",
            reject_ledger_insert,
        )

    with Session(engine) as session:

        # Confirm that all account records were rolled back
        for model in (User, Wallet, Transaction):

            count = session.scalar(
                select(func.count()).select_from(model)
            )

            assert count == 0