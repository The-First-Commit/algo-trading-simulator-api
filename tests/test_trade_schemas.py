"""
Paper Trading Schema Tests
"""

from decimal import Decimal
from uuid import uuid4

import pytest

from pydantic import ValidationError

from app.schemas.trade import TradeRequest


def make_trade(**overrides):

    data = {
        "asset_id": str(uuid4()),
        "client_order_id": str(uuid4()),
        "side": "BUY",
        "quantity": "2.50000000",
        "expected_unit_price": "339.98",
        "expected_market_date": "2026-12-30",
    }

    data.update(overrides)

    return data


@pytest.mark.parametrize("side", ["BUY", "SELL"])
def test_valid_trade(side):

    trade = TradeRequest(**make_trade(side=side))

    assert trade.side == side
    assert trade.quantity == Decimal("2.50000000")
    assert trade.expected_unit_price == Decimal("339.98")


@pytest.mark.parametrize(
    "quantity",
    [
        "0",
        "-1",
        "0.000000001",
        "10000000000000000",
        "NaN",
        "Infinity",
        "",
        "abc",
        "1e2",
        1.25,
        True,
        None,
    ],
)
def test_invalid_quantity(quantity):

    with pytest.raises(ValidationError):
        TradeRequest(
            **make_trade(quantity=quantity)
        )


@pytest.mark.parametrize(
    "price",
    [
        "0",
        "-100",
        "NaN",
        "1.123456789",
    ],
)
def test_invalid_expected_price(price):

    with pytest.raises(ValidationError):
        TradeRequest(
            **make_trade(expected_unit_price=price)
        )


def test_invalid_trade_side():

    with pytest.raises(ValidationError):
        TradeRequest(
            **make_trade(side="TRANSFER")
        )


@pytest.mark.parametrize(
    "field",
    ["asset_id", "client_order_id"],
)
def test_invalid_identifier(field):

    with pytest.raises(ValidationError):
        TradeRequest(
            **make_trade(**{field: "invalid-uuid"})
        )


@pytest.mark.parametrize(
    "field",
    ["wallet_id", "user_id", "unit_price", "total_amount"],
)
def test_unexpected_fields_rejected(field):

    with pytest.raises(ValidationError):
        TradeRequest(
            **make_trade(**{field: "unauthorized"})
        )


def test_minimum_fractional_quantity():

    trade = TradeRequest(
        **make_trade(quantity="0.00000001")
    )

    assert trade.quantity == Decimal("0.00000001")


def test_maximum_supported_quantity():

    trade = TradeRequest(
        **make_trade(
            quantity="9999999999999999.99999999"
        )
    )

    assert trade.quantity == Decimal(
        "9999999999999999.99999999"
    )


def test_invalid_market_date():

    with pytest.raises(ValidationError):
        TradeRequest(
            **make_trade(
                expected_market_date="invalid-date"
            )
        )