"""
Wallet Database Model

Stores the virtual cash balance of each registered user.
"""

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
    text,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class Wallet(Base):
    """
    Represents a user's virtual trading wallet.
    """

    # Database table name
    __tablename__ = "wallets"

    # Database integrity constraints
    __table_args__ = (
        # Each user can have only one wallet
        UniqueConstraint(
            "user_id",
            name="uq_wallets_user_id",
        ),

        # Prevent negative and out-of-range wallet balances
        CheckConstraint(
            "balance >= 0 AND "
            "balance <= 9999999999999999.99999999",
            name="ck_wallets_balance_range",
        ),

        # Support USD as the initial base currency
        CheckConstraint(
            "currency = 'USD'",
            name="ck_wallets_currency",
        ),
    )

    # Unique wallet ID
    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4,
    )

    # Connect wallet with its registered user
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # Store virtual money using decimal precision
    balance: Mapped[Decimal] = mapped_column(
        Numeric(24, 8),
        nullable=False,
        default=Decimal("0.00"),
        server_default=text("0"),
    )

    # Wallet currency
    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="USD",
        server_default="USD",
    )

    # Automatically record wallet creation time
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )