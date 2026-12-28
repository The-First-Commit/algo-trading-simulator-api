"""
Holding Model Test Cases

Verifies portfolio holdings, decimal precision,
unique constraints and financial integrity.
"""

from decimal import Decimal
from uuid import uuid4

import pytest

from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.database import Base
from app.models import User, Wallet, Asset, Holding


@pytest.fixture
def db_session():
    """
    Create an isolated temporary database for each test.
    """

    engine = create_engine("sqlite:///:memory:")

    # SQLite requires foreign key enforcement to be enabled.
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    # Create all the tables required for Holding tests.
    Base.metadata.create_all(
        engine,
        tables=[
            User.__table__,
            Wallet.__table__,
            Asset.__table__,
            Holding.__table__,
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
    Create a reusable user, wallet and financial asset.
    """

    # Create a sample user.
    user = User(
        full_name="Test Trader",
        email="trader@example.com",
        password_hash="test_password_hash",
    )

    db_session.add(user)
    db_session.flush()

    # Create the user's virtual wallet.
    wallet = Wallet(
        user_id=user.id,
        balance=Decimal("10000.00"),
        currency="USD",
    )

    # Create a sample cryptocurrency.
    asset = Asset(
        symbol="BTC",
        name="Bitcoin",
        asset_type="CRYPTO",
        exchange="CRYPTO",
        quote_currency="USD",
    )

    db_session.add_all([wallet, asset])
    db_session.commit()

    return wallet, asset


def make_holding(sample_data, **overrides):
    """
    Create a reusable sample holding.

    Individual tests can override particular values.
    """

    wallet, asset = sample_data

    data = {
        "wallet_id": wallet.id,
        "asset_id": asset.id,
        "quantity": Decimal("0.05"),
        "cost_basis": Decimal("3000.00"),
    }

    data.update(overrides)

    return Holding(**data)


def test_create_holding(db_session, sample_data):
    """
    Verify that a valid holding can be created.
    """

    holding = make_holding(sample_data)

    db_session.add(holding)
    db_session.commit()

    assert holding.id is not None
    assert holding.quantity == Decimal("0.05")
    assert holding.cost_basis == Decimal("3000.00")
    assert holding.average_buy_price == Decimal("60000.00")
    assert holding.created_at is not None


def test_zero_holding(db_session, sample_data):
    """
    Verify that a holding with zero quantity
    and zero cost is allowed.
    """

    holding = make_holding(
        sample_data,
        quantity=Decimal("0"),
        cost_basis=Decimal("0"),
    )

    db_session.add(holding)
    db_session.commit()

    assert holding.quantity == Decimal("0")
    assert holding.cost_basis == Decimal("0")
    assert holding.average_buy_price == Decimal("0")


def test_decimal_quantity(db_session, sample_data):
    """
    Verify that fractional cryptocurrency quantities
    are stored with eight decimal places.
    """

    holding = make_holding(
        sample_data,
        quantity=Decimal("0.12345678"),
        cost_basis=Decimal("1234.56780000"),
    )

    db_session.add(holding)
    db_session.commit()

    assert holding.quantity == Decimal("0.12345678")
    assert holding.cost_basis == Decimal("1234.56780000")
    assert holding.average_buy_price == Decimal("10000")


def test_duplicate_holding_rejected(
    db_session,
    sample_data,
):
    """
    Prevent duplicate holdings for the same
    wallet and asset combination.
    """

    first_holding = make_holding(sample_data)

    db_session.add(first_holding)
    db_session.commit()

    second_holding = make_holding(sample_data)

    db_session.add(second_holding)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


@pytest.mark.parametrize(
    "quantity, cost_basis",
    [
        ("-1", "100"),
        ("1", "-100"),
        ("0", "100"),
        ("1", "0"),
    ],
)
def test_invalid_holding_values(
    db_session,
    sample_data,
    quantity,
    cost_basis,
):
    """
    Reject negative quantities, negative costs
    and inconsistent financial values.
    """

    holding = make_holding(
        sample_data,
        quantity=Decimal(quantity),
        cost_basis=Decimal(cost_basis),
    )

    db_session.add(holding)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_invalid_wallet_rejected(
    db_session,
    sample_data,
):
    """
    Prevent holdings from referencing
    a wallet that does not exist.
    """

    holding = make_holding(
        sample_data,
        wallet_id=uuid4(),
    )

    db_session.add(holding)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_invalid_asset_rejected(
    db_session,
    sample_data,
):
    """
    Prevent holdings from referencing
    an asset that does not exist.
    """

    holding = make_holding(
        sample_data,
        asset_id=uuid4(),
    )

    db_session.add(holding)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()