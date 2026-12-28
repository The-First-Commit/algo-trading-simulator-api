"""
Transaction Ledger Model

Stores the financial history of virtual trading wallets.

Supports initial credit, asset purchases and asset sales.
"""

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Uuid,
    func,
    text,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class Transaction(Base):
    """
    Represents a financial transaction performed
    on a user's virtual trading wallet.
    """

    # Database table name
    __tablename__ = "transactions"

    # Database integrity constraints
    __table_args__ = (

        # Allow only supported transaction types.
        CheckConstraint(
            "transaction_type IN "
            "('INITIAL_CREDIT', 'BUY', 'SELL')",
            name="ck_transactions_type",
        ),

        # Every transaction must have a positive amount.
        CheckConstraint(
            "total_amount > 0 AND "
            "total_amount <= 9999999999999999.99999999",
            name="ck_transactions_amount_range",
        ),

        # Reject invalid asset quantities.
        CheckConstraint(
            "quantity IS NULL OR "
            "(quantity > 0 AND "
            "quantity <= 9999999999999999.99999999)",
            name="ck_transactions_quantity_range",
        ),

        # Reject invalid execution prices.
        CheckConstraint(
            "unit_price IS NULL OR "
            "(unit_price > 0 AND "
            "unit_price <= 9999999999999999.99999999)",
            name="ck_transactions_price_range",
        ),

        # Initial credits must not reference an asset.
        # BUY and SELL must contain complete trade details.
        CheckConstraint(
            "("
            "transaction_type = 'INITIAL_CREDIT' "
            "AND asset_id IS NULL "
            "AND quantity IS NULL "
            "AND unit_price IS NULL"
            ") OR ("
            "transaction_type IN ('BUY', 'SELL') "
            "AND asset_id IS NOT NULL "
            "AND quantity IS NOT NULL "
            "AND unit_price IS NOT NULL"
            ")",
            name="ck_transactions_required_fields",
        ),

        # Validate the transaction amount.
        CheckConstraint(
            "transaction_type = 'INITIAL_CREDIT' OR "
            "total_amount = round(quantity * unit_price, 8)",
            name="ck_transactions_amount_consistency",
        ),

        # Allow only one initial wallet credit.
        Index(
            "uq_transactions_initial_credit_wallet",
            "wallet_id",
            unique=True,
            postgresql_where=text(
                "transaction_type = 'INITIAL_CREDIT'"
            ),
            sqlite_where=text(
                "transaction_type = 'INITIAL_CREDIT'"
            ),
        ),

        # Improve wallet transaction history queries.
        Index(
            "ix_transactions_wallet_created_at",
            "wallet_id",
            "created_at",
        ),
    )

    # Unique transaction identifier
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

    # Asset involved in BUY or SELL transactions.
    # Initial credit transactions do not require an asset.
    asset_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("assets.id", ondelete="RESTRICT"),
        nullable=True,
    )

    # Type of financial transaction
    transaction_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    # Number of asset units purchased or sold
    quantity: Mapped[Decimal | None] = mapped_column(
        Numeric(24, 8),
        nullable=True,
    )

    # Asset price at the time of trade execution
    unit_price: Mapped[Decimal | None] = mapped_column(
        Numeric(24, 8),
        nullable=True,
    )

    # Total transaction value in USD.
    # Always stored as a positive amount.
    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(24, 8),
        nullable=False,
    )

    # Transaction creation timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    @property
    def cash_delta(self) -> Decimal:
        """
        Calculate the transaction's effect
        on the wallet's cash balance.
        """

        # Buying an asset decreases available cash.
        if self.transaction_type == "BUY":
            return -self.total_amount

        # Selling an asset or receiving initial credit
        # increases available cash.
        return self.total_amount
