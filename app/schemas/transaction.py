"""
Transaction History Response Schemas
"""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class TransactionResponse(BaseModel):
    """
    Represents an immutable wallet ledger entry.
    """

    transaction_id: UUID

    transaction_type: Literal[
        "INITIAL_CREDIT",
        "BUY",
        "SELL",
    ]

    asset_id: UUID | None

    symbol: str | None
    asset_name: str | None
    asset_type: str | None

    quantity: Decimal | None
    unit_price: Decimal | None

    total_amount: Decimal

    # Signed effect on wallet cash balance.
    cash_delta: Decimal

    currency: Literal["USD"]

    created_at: datetime


class TransactionHistoryResponse(BaseModel):
    """
    Paginated transaction history.
    """

    items: list[TransactionResponse]

    limit: int
    offset: int
    has_more: bool