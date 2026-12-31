"""
Market API Response Schemas

Defines public asset information returned
to authenticated trading simulator users.
"""

from typing import Literal
from uuid import UUID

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