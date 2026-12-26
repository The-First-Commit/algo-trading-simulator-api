"""
Holding Database Model

Tracks the assets owned by a user's virtual wallet.
"""

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    UniqueConstraint,
    Uuid,
    func,
    text,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class Holding(Base):
    """
    Represents a wallet's ownership of a financial asset.
    """

    # Database table name
    __tablename__ = "holdings"

    # Database and financial integrity constraints
    __table_args__ = (
        # Prevent duplicate holdings for the same wallet
        # and asset combination
        UniqueConstraint(
            "wallet_id",
            "asset_id",
            name="uq_holdings_wallet_asset",
        ),

        # Prevent negative or out-of-range quantities
        CheckConstraint(
            "quantity >= 0 AND "
            "quantity <= 9999999999999999.99999999",
            name="ck_holdings_quantity_range",
        ),

        # Prevent negative or out-of-range acquisition costs
        CheckConstraint(
            "cost_basis >= 0 AND "
            "cost_basis <= 9999999999999999.99999999",
            name="ck_holdings_cost_basis_range",
        ),

        # Ensure consistency between quantity and cost
        CheckConstraint(
            "(quantity = 0 AND cost_basis = 0) OR "
            "(quantity > 0 AND cost_basis > 0)",
            name="ck_holdings_quantity_cost",
        ),
    )

    # Unique holding identifier
    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4,
    )

    # Reference to the user's wallet
    wallet_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("wallets.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # Reference to the purchased asset
    asset_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("assets.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # Total quantity of the asset currently owned
    quantity: Mapped[Decimal] = mapped_column(
        Numeric(24, 8),
        nullable=False,
        default=Decimal("0"),
        server_default=text("0"),
    )

    # Total acquisition cost of the currently held quantity
    cost_basis: Mapped[Decimal] = mapped_column(
        Numeric(24, 8),
        nullable=False,
        default=Decimal("0"),
        server_default=text("0"),
    )

    # Holding creation timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    @property
    def average_buy_price(self) -> Decimal:
        """
        Calculate the average purchase price.
        """

        # Prevent division by zero
        if self.quantity == 0:
            return Decimal("0")

        return self.cost_basis / self.quantity
    