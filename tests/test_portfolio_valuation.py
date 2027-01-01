"""
Aggregate Portfolio Valuation Tests
"""

from decimal import Decimal

import pytest

from app.services.valuation import (
    HoldingValuationInput,
    calculate_portfolio_valuation,
    ValuationError,
)


def make_holding(
    quantity="2",
    cost_basis="200",
    market_price="120",
):

    return HoldingValuationInput(
        quantity=Decimal(quantity),
        cost_basis=Decimal(cost_basis),
        market_price=(
            Decimal(market_price)
            if market_price is not None
            else None
        ),
    )


def test_cash_only_portfolio():

    result = calculate_portfolio_valuation(
        cash_balance=Decimal("10000"),
        holdings=[],
    )

    assert result.total_portfolio_value == Decimal("10000")
    assert result.market_value == Decimal("0")
    assert result.unrealized_pnl == Decimal("0")
    assert result.unrealized_return_percentage is None


def test_multiple_asset_portfolio():

    result = calculate_portfolio_valuation(
        cash_balance=Decimal("9700"),
        holdings=[
            make_holding(),
            make_holding(
                quantity="1",
                cost_basis="100",
                market_price="80",
            ),
        ],
    )

    assert result.invested_cost == Decimal("300")
    assert result.market_value == Decimal("320")

    assert result.total_portfolio_value == Decimal(
        "10020"
    )

    assert result.unrealized_pnl == Decimal("20")

    assert result.unrealized_return_percentage == Decimal(
        "6.67"
    )


def test_missing_market_price():

    result = calculate_portfolio_valuation(
        cash_balance=Decimal("9700"),
        holdings=[
            make_holding(),
            make_holding(
                quantity="1",
                cost_basis="100",
                market_price=None,
            ),
        ],
    )

    assert result.invested_cost == Decimal("300")

    assert result.priced_holdings == 1
    assert result.unpriced_holdings == 1

    assert result.priced_market_value == Decimal("240")

    assert result.market_value is None
    assert result.total_portfolio_value is None
    assert result.unrealized_pnl is None


def test_all_market_prices_unavailable():

    result = calculate_portfolio_valuation(
        cash_balance=Decimal("9800"),
        holdings=[
            make_holding(market_price=None),
        ],
    )

    assert result.priced_holdings == 0
    assert result.unpriced_holdings == 1
    assert result.total_portfolio_value is None


def test_portfolio_loss():

    result = calculate_portfolio_valuation(
        cash_balance=Decimal("9800"),
        holdings=[
            make_holding(market_price="80"),
        ],
    )

    assert result.total_portfolio_value == Decimal("9960")

    assert result.unrealized_pnl == Decimal("-40")

    assert result.unrealized_return_percentage == Decimal(
        "-20"
    )


@pytest.mark.parametrize(
    "balance",
    [
        Decimal("-1"),
        Decimal("NaN"),
        Decimal("Infinity"),
    ],
)
def test_invalid_cash_balance(balance):

    with pytest.raises(ValuationError):

        calculate_portfolio_valuation(
            cash_balance=balance,
            holdings=[],
        )