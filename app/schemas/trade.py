"""
Paper Trading Schemas

Validates trading requests and defines
financial transaction response structures.
"""

import re

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


MAX_FINANCIAL_VALUE = Decimal(
    "9999999999999999.99999999"
)


PositiveDecimal = Annotated[
    Decimal,
    Field(
        gt=Decimal("0"),
        le=MAX_FINANCIAL_VALUE,
        max_digits=24,
        decimal_places=8,
    ),
]


class TradeRequest(BaseModel):
    """
    Validate virtual BUY and SELL requests.
    """

    model_config = ConfigDict(extra="forbid")

    # Asset selected by the authenticated user.
    asset_id: UUID

    # Unique identifier for safe order retries.
    client_order_id: UUID

    # Supported trading actions.
    side: Literal["BUY", "SELL"]

    # Number of units requested.
    quantity: PositiveDecimal

    # Price displayed to the user before confirmation.
    # The server must independently verify this price.
    expected_unit_price: PositiveDecimal

    expected_market_date: date

    @field_validator(
        "quantity",
        "expected_unit_price",
        mode="before",
    )
    @classmethod
    def validate_decimal_input(cls, value):
        """
        Accept decimal strings without float precision loss.
        """

        if not isinstance(value, str):
            raise ValueError(
                "Financial values must be decimal strings."
            )

        if not re.fullmatch(
            r"[0-9]{1,16}(?:\.[0-9]{1,8})?",
            value,
        ):
            raise ValueError(
                "Invalid decimal format or precision."
            )

        return value


class TradeResponse(BaseModel):
    """
    Successful virtual trade execution details.
    """

    transaction_id: UUID
    client_order_id: UUID

    asset_id: UUID
    symbol: str

    side: Literal["BUY", "SELL"]

    quantity: Decimal
    unit_price: Decimal
    total_amount: Decimal

    cash_balance: Decimal
    holding_quantity: Decimal
    holding_cost_basis: Decimal

    currency: Literal["USD"]

    price_provider: str
    market_date: date
    data_type: str

    created_at: datetime