"""
Market API Response Schemas

Defines public asset information returned
to authenticated trading simulator users.
"""

from typing import Literal
from uuid import UUID
from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict


class MarketAssetResponse(BaseModel):
    """Represents a supported financial asset."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    symbol: str
    name: str

    asset_type: Literal["STOCK", "CRYPTO"]

    exchange: str
    quote_currency: str
    is_active: bool
class MarketQuoteResponse(BaseModel):
    """Market quote with provider and cache transparency."""

    asset_id: UUID

    symbol: str
    asset_type: str

    price: Decimal
    currency: str

    provider: str
    data_type: str

    market_date: date
    market_timestamp: datetime | None
    fetched_at: datetime

    cache_status: Literal["PROVIDER", "CACHED", "STALE"]
