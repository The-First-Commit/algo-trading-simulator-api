"""
Asset Catalog Tests

Verify asset initialization, duplicate prevention,
existing data preservation and transaction rollback.
"""

import pytest

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.database import Base
from app.models import Asset

from app.services.asset_catalog import (
    DEFAULT_ASSETS,
    seed_assets,
)


@pytest.fixture
def db_session():
    """Create an isolated test database."""

    engine = create_engine("sqlite:///:memory:")

    Base.metadata.create_all(
        engine,
        tables=[Asset.__table__],
    )

    try:
        with Session(engine) as session:
            yield session

    finally:
        engine.dispose()


def test_seed_default_assets(db_session):
    """Register all supported assets."""

    inserted = seed_assets(db_session)

    db_session.commit()

    assets = db_session.scalars(
        select(Asset)
    ).all()

    assert inserted == len(DEFAULT_ASSETS)
    assert len(assets) == 14

    assert sum(
        asset.asset_type == "STOCK"
        for asset in assets
    ) == 8

    assert sum(
        asset.asset_type == "CRYPTO"
        for asset in assets
    ) == 6

    assert all(
        asset.quote_currency == "USD"
        for asset in assets
    )


def test_duplicate_seed_prevention(db_session):
    """Repeated initialization must not create duplicates."""

    first_insert = seed_assets(db_session)
    db_session.commit()

    second_insert = seed_assets(db_session)
    db_session.commit()

    assets = db_session.scalars(
        select(Asset)
    ).all()

    assert first_insert == 14
    assert second_insert == 0
    assert len(assets) == 14


def test_existing_asset_preserved(db_session):
    """Seeding must not overwrite existing asset details."""

    existing = Asset(
        symbol="AAPL",
        name="Existing Apple Asset",
        asset_type="STOCK",
        exchange="NASDAQ",
        is_active=False,
    )

    db_session.add(existing)
    db_session.commit()

    original_id = existing.id

    inserted = seed_assets(db_session)
    db_session.commit()

    asset = db_session.scalar(
        select(Asset).where(
            Asset.symbol == "AAPL"
        )
    )

    assert inserted == 13
    assert asset.id == original_id
    assert asset.name == "Existing Apple Asset"
    assert asset.is_active is False


def test_catalog_transaction_rollback(db_session):
    """Uncommitted catalog changes can be rolled back."""

    inserted = seed_assets(db_session)

    assert inserted == 14

    db_session.rollback()

    assets = db_session.scalars(
        select(Asset)
    ).all()

    assert assets == []