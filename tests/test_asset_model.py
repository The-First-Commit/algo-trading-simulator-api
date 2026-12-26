"""
Asset Model Test Cases

Verifies stock and cryptocurrency creation,
asset uniqueness and database integrity constraints.
"""

import pytest

from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.database import Base
from app.models import Asset


@pytest.fixture
def db_session():
    """
    Create a temporary database for each test.
    """

    engine = create_engine("sqlite:///:memory:")

    # Create the Asset table
    Base.metadata.create_all(
        engine,
        tables=[Asset.__table__],
    )

    try:
        with Session(engine) as session:
            yield session

    finally:
        engine.dispose()


def make_asset(**overrides):
    """
    Create a reusable sample asset.

    Individual tests can override specific values.
    """

    data = {
        "symbol": "AAPL",
        "name": "Apple Inc.",
        "asset_type": "STOCK",
        "exchange": "NASDAQ",
    }

    data.update(overrides)

    return Asset(**data)


def test_create_stock(db_session):
    """
    Verify that a stock asset can be created.
    """

    asset = make_asset()

    db_session.add(asset)
    db_session.commit()

    assert asset.id is not None
    assert asset.symbol == "AAPL"
    assert asset.asset_type == "STOCK"
    assert asset.quote_currency == "USD"
    assert asset.is_active is True
    assert asset.created_at is not None


def test_create_crypto(db_session):
    """
    Verify that a cryptocurrency can be created.
    """

    asset = make_asset(
        symbol="BTC",
        name="Bitcoin",
        asset_type="CRYPTO",
        exchange="CRYPTO",
    )

    db_session.add(asset)
    db_session.commit()

    assert asset.symbol == "BTC"
    assert asset.asset_type == "CRYPTO"


def test_duplicate_asset_rejected(db_session):
    """
    Prevent duplicate assets on the same market.
    """

    db_session.add(make_asset())
    db_session.commit()

    db_session.add(make_asset())

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_same_symbol_different_exchange(db_session):
    """
    Allow the same symbol on different exchanges.
    """

    first_asset = make_asset(exchange="NASDAQ")

    second_asset = make_asset(exchange="NYSE")

    db_session.add_all([first_asset, second_asset])
    db_session.commit()

    assert first_asset.id != second_asset.id


def test_invalid_asset_type(db_session):
    """
    Reject unsupported asset categories.
    """

    asset = make_asset(asset_type="INVALID")

    db_session.add(asset)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


@pytest.mark.parametrize(
    "symbol",
    ["aapl", "", " AAPL "],
)
def test_invalid_symbol(db_session, symbol):
    """
    Reject lowercase, empty and incorrectly formatted 
    ticker symbols.
    """

    asset = make_asset(symbol=symbol)

    db_session.add(asset)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_invalid_quote_currency(db_session):
    """
    Reject unsupported pricing currencies.
    """

    asset = make_asset(quote_currency="EUR")

    db_session.add(asset)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()