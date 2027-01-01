"""Tests for the market order request schema."""

from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.trade import MarketOrderRequest


def build(**overrides):
    data = {"symbol": "AAPL", "quantity": "2.5", "client_order_id": str(uuid4())}
    data.update(overrides)
    return MarketOrderRequest(**data)


def test_valid_order_is_normalized():
    order = build(symbol=" aapl ")

    assert order.symbol == "AAPL"
    assert order.quantity == Decimal("2.5")


def test_smallest_quantity_is_accepted():
    assert build(quantity="0.00000001").quantity == Decimal("0.00000001")


@pytest.mark.parametrize(
    "quantity",
    ["0", "-1", "0.000000001", "10000000000000000", "NaN", "Infinity", "abc"],
)
def test_invalid_quantity_is_rejected(quantity):
    with pytest.raises(ValidationError):
        build(quantity=quantity)


@pytest.mark.parametrize("symbol", ["", "   ", "A" * 31])
def test_invalid_symbol_is_rejected(symbol):
    with pytest.raises(ValidationError):
        build(symbol=symbol)


def test_invalid_client_order_id_is_rejected():
    with pytest.raises(ValidationError):
        build(client_order_id="not-a-uuid")


def test_client_cannot_send_price():
    with pytest.raises(ValidationError):
        build(price="1")
