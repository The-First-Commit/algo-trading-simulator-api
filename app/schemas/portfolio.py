"""
Portfolio Response Schemas

Defines the structure of authenticated wallet
and portfolio information returned by the API.
"""

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class PortfolioHoldingResponse(BaseModel):
    """Represents an asset currently owned by a user."""

    asset_id: UUID
    symbol: str
    name: str
    asset_type: str
    exchange: str

    # Use Decimal for accurate financial values
    quantity: Decimal
    cost_basis: Decimal


class PortfolioSummaryResponse(BaseModel):
    """Represents the user's current financial portfolio."""

    wallet_id: UUID
    currency: str

    # Available virtual cash
    cash_balance: Decimal

    # Total acquisition cost of currently owned assets
    invested_cost: Decimal

    # Number of different assets currently held
    holdings_count: int

    holdings: list[PortfolioHoldingResponse]