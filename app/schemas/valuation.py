"""
Portfolio Valuation API Schemas
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class HoldingValuationResponse(BaseModel):

    asset_id: UUID
    symbol: str
    name: str
    asset_type: str

    quantity: Decimal
    cost_basis: Decimal

    market_price: Decimal | None = None
    market_value: Decimal | None = None

    unrealized_pnl: Decimal | None = None
    return_percentage: Decimal | None = None

    price_status: Literal[
        "AVAILABLE",
        "UNAVAILABLE",
    ]

    price_provider: str | None = None
    market_date: date | None = None

    data_type: str | None = None
    cache_status: str | None = None


class PortfolioValuationResponse(BaseModel):

    wallet_id: UUID
    currency: Literal["USD"]

    cash_balance: Decimal
    invested_cost: Decimal

    priced_holdings: int
    unpriced_holdings: int

    priced_market_value: Decimal

    market_value: Decimal | None

    total_portfolio_value: Decimal | None

    unrealized_pnl: Decimal | None

    unrealized_return_percentage: Decimal | None

    valuation_status: Literal[
        "COMPLETE",
        "PARTIAL",
        "UNAVAILABLE",
    ]

    calculated_at: datetime

    holdings: list[HoldingValuationResponse]