"""
Portfolio Valuation Tests
"""

from decimal import Decimal

import pytest

from app.services.valuation import (
    calculate_holding_valuation,
    ValuationError,
)


def test_profitable_holding():

    result = calculate_holding_valuation(
        quantity=Decimal("2"),
        cost_basis=Decimal("200"),
        market_price=Decimal("120"),
    )

    assert result.market_value == Decimal("240")

    assert result.unrealized_pnl == Decimal("40")

    assert result.return_percentage == Decimal("20")


def test_loss_making_holding():

    result = calculate_holding_valuation(
        quantity=Decimal("2"),
        cost_basis=Decimal("200"),
        market_price=Decimal("80"),
    )

    assert result.market_value == Decimal("160")

    assert result.unrealized_pnl == Decimal("-40")

    assert result.return_percentage == Decimal("-20")


def test_break_even_holding():

    result = calculate_holding_valuation(
        quantity=Decimal("2"),
        cost_basis=Decimal("200"),
        market_price=Decimal("100"),
    )

    assert result.unrealized_pnl == Decimal("0")

    assert result.return_percentage == Decimal("0")


def test_fractional_asset_valuation():

    result = calculate_holding_valuation(
        quantity=Decimal("0.12345678"),
        cost_basis=Decimal("0.20"),
        market_price=Decimal("2"),
    )

    assert result.market_value == Decimal(
        "0.24691356"
    )

    assert result.unrealized_pnl == Decimal(
        "0.04691356"
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"quantity": Decimal("0")},
        {"quantity": Decimal("-1")},
        {"cost_basis": Decimal("0")},
        {"market_price": Decimal("0")},
        {"market_price": Decimal("NaN")},
        {"market_price": Decimal("Infinity")},
    ],
)
def test_invalid_valuation_inputs(overrides):

    data = {
        "quantity": Decimal("2"),
        "cost_basis": Decimal("200"),
        "market_price": Decimal("100"),
    }

    data.update(overrides)

    with pytest.raises(ValuationError):
        calculate_holding_valuation(**data)