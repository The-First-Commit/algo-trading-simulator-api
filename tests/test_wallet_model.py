"""
Wallet Model Test Cases

Tests wallet creation, decimal precision,
and database integrity constraints.
"""

from decimal import Decimal
from uuid import uuid4

import pytest

from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.database import Base
from app.models import User, Wallet


@pytest.fixture
def db_session():
    """
    Create a temporary database for each test.
    """

    engine = create_engine("sqlite:///:memory:")

    # Enable foreign key validation in SQLite
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    # Create the required database tables
    Base.metadata.create_all(
        engine,
        tables=[User.__table__, Wallet.__table__],
    )

    try:
        # Provide a temporary database session
        with Session(engine) as session:
            yield session

    finally:
        # Release database resources
        engine.dispose()


@pytest.fixture
def test_user(db_session):
    """
    Create a sample user for wallet testing.
    """

    user = User(
        full_name="Test User",
        email="wallet@example.com",
        password_hash="test_only_hash",
    )

    db_session.add(user)
    db_session.commit()

    return user


def test_create_wallet(db_session, test_user):
    """
    Verify successful wallet creation.
    """

    wallet = Wallet(user_id=test_user.id)

    db_session.add(wallet)
    db_session.commit()

    assert wallet.id is not None
    assert wallet.balance == Decimal("0.00")
    assert wallet.currency == "USD"


def test_decimal_balance(db_session, test_user):
    """
    Verify that a fractional balance is stored correctly.
    """

    wallet = Wallet(
        user_id=test_user.id,
        balance=Decimal("100.12500000"),
    )

    db_session.add(wallet)
    db_session.commit()
    db_session.refresh(wallet)

    assert wallet.balance == Decimal("100.12500000")


def test_negative_balance_rejected(db_session, test_user):
    """
    Verify that negative wallet balances are rejected.
    """

    wallet = Wallet(
        user_id=test_user.id,
        balance=Decimal("-100.00"),
    )

    db_session.add(wallet)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_duplicate_wallet_rejected(db_session, test_user):
    """
    Verify that one user cannot own multiple wallets.
    """

    first_wallet = Wallet(user_id=test_user.id)

    db_session.add(first_wallet)
    db_session.commit()

    second_wallet = Wallet(user_id=test_user.id)

    db_session.add(second_wallet)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_invalid_currency_rejected(db_session, test_user):
    """
    Verify that unsupported currencies are rejected.
    """

    wallet = Wallet(
        user_id=test_user.id,
        currency="EUR",
    )

    db_session.add(wallet)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_invalid_user_rejected(db_session):
    """
    Verify that a wallet cannot belong to a nonexistent user.
    """

    wallet = Wallet(user_id=uuid4())

    db_session.add(wallet)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()