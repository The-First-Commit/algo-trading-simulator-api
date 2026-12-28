"""
Transaction Ledger Model Test Cases

Verifies transaction types, financial precision,
required fields and database integrity.
"""

from decimal import Decimal
from uuid import uuid4

import pytest

from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.database import Base
from app.models import User, Wallet, Asset, Transaction


@pytest.fixture
def db_session():
    """
    Create an isolated temporary database for each test.
    """

    engine = create_engine("sqlite:///:memory:")

    # Enable foreign key enforcement in SQLite.
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    # Create database tables required for Transaction tests.
    Base.metadata.create_all(
        engine,
        tables=[
            User.__table__,
            Wallet.__table__,
            Asset.__table__,
            Transaction.__table__,
        ],
    )

    try:
        with Session(engine) as session:
            yield session

    finally:
        engine.dispose()


@pytest.fixture
def sample_data(db_session):
    """
    Create a sample user, wallet and asset.
    """

    # Create a sample user.
    user = User(
        full_name="Test Trader",
        email="trader@example.com",
        password_hash="test_password_hash",
    )

    db_session.add(user)
    db_session.flush()

    # Create a virtual wallet.
    wallet = Wallet(
        user_id=user.id,
        balance=Decimal("10000.00"),
        currency="USD",
    )

    # Create a sample financial asset.
    asset = Asset(
        symbol="AAPL",
        name="Apple Inc.",
        asset_type="STOCK",
        exchange="NASDAQ",
        quote_currency="USD",
    )

    db_session.add_all([wallet, asset])
    db_session.commit()

    return wallet, asset


def make_transaction(sample_data, **overrides):
    """
    Create a reusable sample transaction.

    Individual tests can override specific values.
    """

    wallet, asset = sample_data

    data = {
        "wallet_id": wallet.id,
        "asset_id": asset.id,
        "transaction_type": "BUY",
        "quantity": Decimal("10"),
        "unit_price": Decimal("150"),
        "total_amount": Decimal("1500"),
    }

    data.update(overrides)

    return Transaction(**data)


def test_initial_credit(db_session, sample_data):
    """
    Verify initial virtual currency credit records.
    """

    transaction = make_transaction(
        sample_data,
        transaction_type="INITIAL_CREDIT",
        asset_id=None,
        quantity=None,
        unit_price=None,
        total_amount=Decimal("10000"),
    )

    db_session.add(transaction)
    db_session.commit()

    assert transaction.id is not None
    assert transaction.created_at is not None
    assert transaction.cash_delta == Decimal("10000")


@pytest.mark.parametrize(
    "transaction_type, expected_delta",
    [
        ("BUY", Decimal("-1500")),
        ("SELL", Decimal("1500")),
    ],
)
def test_valid_trade(
    db_session,
    sample_data,
    transaction_type,
    expected_delta,
):
    """
    Verify valid BUY and SELL transactions
    and their effects on the wallet balance.
    """

    transaction = make_transaction(
        sample_data,
        transaction_type=transaction_type,
    )

    db_session.add(transaction)
    db_session.commit()

    assert transaction.id is not None
    assert transaction.quantity == Decimal("10")
    assert transaction.unit_price == Decimal("150")
    assert transaction.total_amount == Decimal("1500")
    assert transaction.cash_delta == expected_delta


def test_decimal_precision(db_session, sample_data):
    """
    Verify fractional quantities and financial values.
    """

    transaction = make_transaction(
        sample_data,
        quantity=Decimal("0.12345678"),
        unit_price=Decimal("10000"),
        total_amount=Decimal("1234.56780000"),
    )

    db_session.add(transaction)
    db_session.commit()

    assert transaction.quantity == Decimal("0.12345678")
    assert transaction.total_amount == Decimal("1234.56780000")
    assert transaction.cash_delta == Decimal("-1234.56780000")


def test_invalid_transaction_type(
    db_session,
    sample_data,
):
    """
    Reject unsupported transaction categories.
    """

    transaction = make_transaction(
        sample_data,
        transaction_type="INVALID",
    )

    db_session.add(transaction)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


@pytest.mark.parametrize(
    "amount",
    ["0", "-100"],
)
def test_invalid_total_amount(
    db_session,
    sample_data,
    amount,
):
    """
    Reject zero and negative transaction amounts.
    """

    transaction = make_transaction(
        sample_data,
        total_amount=Decimal(amount),
    )

    db_session.add(transaction)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


@pytest.mark.parametrize(
    "field, value",
    [
        ("quantity", Decimal("0")),
        ("quantity", Decimal("-1")),
        ("unit_price", Decimal("0")),
        ("unit_price", Decimal("-100")),
    ],
)
def test_invalid_trade_values(
    db_session,
    sample_data,
    field,
    value,
):
    """
    Reject zero or negative trade quantities and prices.
    """

    transaction = make_transaction(
        sample_data,
        **{field: value},
    )

    db_session.add(transaction)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


@pytest.mark.parametrize(
    "transaction_type",
    ["BUY", "SELL"],
)
@pytest.mark.parametrize(
    "missing_field",
    ["asset_id", "quantity", "unit_price"],
)
def test_missing_trade_details(
    db_session,
    sample_data,
    transaction_type,
    missing_field,
):
    """
    BUY and SELL transactions must contain
    complete asset, quantity and price details.
    """

    transaction = make_transaction(
        sample_data,
        transaction_type=transaction_type,
        **{missing_field: None},
    )

    db_session.add(transaction)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


@pytest.mark.parametrize(
    "invalid_field",
    ["asset_id", "quantity", "unit_price"],
)
def test_invalid_initial_credit_details(
    db_session,
    sample_data,
    invalid_field,
):
    """
    Initial wallet credits must not contain
    asset-specific trading information.
    """

    wallet, asset = sample_data

    data = {
        "transaction_type": "INITIAL_CREDIT",
        "asset_id": None,
        "quantity": None,
        "unit_price": None,
        "total_amount": Decimal("10000"),
    }

    invalid_values = {
        "asset_id": asset.id,
        "quantity": Decimal("1"),
        "unit_price": Decimal("100"),
    }

    data[invalid_field] = invalid_values[invalid_field]

    transaction = make_transaction(
        sample_data,
        **data,
    )

    db_session.add(transaction)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_invalid_wallet_rejected(
    db_session,
    sample_data,
):
    """
    Prevent transactions for non-existent wallets.
    """

    transaction = make_transaction(
        sample_data,
        wallet_id=uuid4(),
    )

    db_session.add(transaction)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_invalid_asset_rejected(
    db_session,
    sample_data,
):
    """
    Prevent transactions for non-existent assets.
    """

    transaction = make_transaction(
        sample_data,
        asset_id=uuid4(),
    )

    db_session.add(transaction)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()

@pytest.mark.parametrize(
    "transaction_type",
    ["BUY", "SELL"],
)
def test_inconsistent_transaction_amount(
    db_session,
    sample_data,
    transaction_type,
):
    """
    Reject incorrect transaction amounts.
    """

    transaction = make_transaction(
        sample_data,
        transaction_type=transaction_type,
        quantity=Decimal("10"),
        unit_price=Decimal("150"),
        total_amount=Decimal("1"),
    )

    db_session.add(transaction)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_duplicate_initial_credit_rejected(
    db_session,
    sample_data,
):
    """
    Prevent duplicate initial wallet credits.
    """

    first_credit = make_transaction(
        sample_data,
        transaction_type="INITIAL_CREDIT",
        asset_id=None,
        quantity=None,
        unit_price=None,
        total_amount=Decimal("10000"),
    )

    db_session.add(first_credit)
    db_session.commit()

    second_credit = make_transaction(
        sample_data,
        transaction_type="INITIAL_CREDIT",
        asset_id=None,
        quantity=None,
        unit_price=None,
        total_amount=Decimal("10000"),
    )

    db_session.add(second_credit)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_rounded_transaction_amount(
    db_session,
    sample_data,
):
    """
    Verify eight-decimal-place monetary rounding.
    """

    transaction = make_transaction(
        sample_data,
        quantity=Decimal("1.23456789"),
        unit_price=Decimal("1.1"),
        total_amount=Decimal("1.35802468"),
    )

    db_session.add(transaction)
    db_session.commit()

    assert transaction.total_amount == Decimal("1.35802468")
