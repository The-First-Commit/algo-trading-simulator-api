"""
Asset Database Model

Stores information about stocks and cryptocurrencies
available in the trading simulator.
"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    String,
    UniqueConstraint,
    Uuid,
    func,
    true,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class Asset(Base):
    """
    Represents a tradable stock or cryptocurrency.
    """

    # Database table name
    __tablename__ = "assets"

    # Database integrity constraints
    __table_args__ = (
        # Prevent duplicate assets on the same market
        UniqueConstraint(
            "symbol",
            "exchange",
            "asset_type",
            name="uq_assets_market_symbol",
        ),

        # Allow supported asset categories only
        CheckConstraint(
            "asset_type IN ('STOCK', 'CRYPTO')",
            name="ck_assets_type",
        ),

        # Ensure symbols are uppercase and non-empty
        CheckConstraint(
            "symbol = upper(symbol) AND "
            "symbol = trim(symbol) AND "
            "length(symbol) > 0",
            name="ck_assets_symbol",
        ),

        # Use USD as the initial pricing currency
        CheckConstraint(
            "quote_currency = 'USD'",
            name="ck_assets_quote_currency",
        ),
    )

    # Unique asset identifier
    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4,
    )

    # Stock or cryptocurrency ticker
    symbol: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    # Full name of the asset
    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    # Asset category: STOCK or CRYPTO
    asset_type: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
    )

    # Exchange or market identifier
    exchange: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    # Currency used for asset pricing
    quote_currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="USD",
        server_default="USD",
    )

    # Indicates whether the asset is tradable
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    # Timestamp when the asset was registered
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )