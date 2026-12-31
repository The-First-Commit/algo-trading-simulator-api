"""
Asset Catalog Service

Registers supported financial assets for the
virtual trading platform.

This service does not generate artificial market prices.
"""

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.db.database import get_session_factory
from app.models import Asset


# Initial supported asset catalog
DEFAULT_ASSETS = (
    ("AAPL", "Apple Inc.", "STOCK", "NASDAQ"),
    ("MSFT", "Microsoft Corporation", "STOCK", "NASDAQ"),
    ("NVDA", "NVIDIA Corporation", "STOCK", "NASDAQ"),
    ("AMZN", "Amazon.com Inc.", "STOCK", "NASDAQ"),
    ("GOOGL", "Alphabet Inc.", "STOCK", "NASDAQ"),
    ("TSLA", "Tesla Inc.", "STOCK", "NASDAQ"),
    ("META", "Meta Platforms Inc.", "STOCK", "NASDAQ"),
    ("AMD", "Advanced Micro Devices", "STOCK", "NASDAQ"),
    ("BTC", "Bitcoin", "CRYPTO", "CRYPTO"),
    ("ETH", "Ethereum", "CRYPTO", "CRYPTO"),
    ("SOL", "Solana", "CRYPTO", "CRYPTO"),
    ("XRP", "XRP", "CRYPTO", "CRYPTO"),
    ("ADA", "Cardano", "CRYPTO", "CRYPTO"),
    ("DOGE", "Dogecoin", "CRYPTO", "CRYPTO"),
)


def seed_assets(db: Session) -> int:
    """
    Register default assets without creating duplicates.

    Transaction ownership remains with the caller.
    """

    records = [
        {
            "symbol": symbol,
            "name": name,
            "asset_type": asset_type,
            "exchange": exchange,
            "quote_currency": "USD",
            "is_active": True,
        }
        for symbol, name, asset_type, exchange
        in DEFAULT_ASSETS
    ]

    # Support PostgreSQL and isolated SQLite tests
    dialect = db.get_bind().dialect.name

    if dialect == "postgresql":
        insert_function = pg_insert

    elif dialect == "sqlite":
        insert_function = sqlite_insert

    else:
        raise RuntimeError("Unsupported database dialect.")

    # Prevent duplicates, including concurrent seed attempts
    statement = (
        insert_function(Asset)
        .values(records)
        .on_conflict_do_nothing(
            index_elements=[
                "symbol",
                "exchange",
                "asset_type",
            ]
        )
        .returning(Asset.id)
    )

    inserted_ids = db.scalars(statement).all()

    return len(inserted_ids)


def main():
    """Initialize the configured database asset catalog."""

    session_factory = get_session_factory()

    # Automatically commit or roll back the seed operation
    with session_factory.begin() as db:
        inserted = seed_assets(db)

    print(f"New assets registered: {inserted}")
    print("Asset catalog initialization completed.")


if __name__ == "__main__":
    main()