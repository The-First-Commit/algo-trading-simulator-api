"""
Financial Trade Calculation Tests
"""

from decimal import Decimal

import pytest

from app.services.trade_math import (
    TradeCalculationError,
    calculate_trade,
)


def calculate(**overrides):

    parameters = {
        "side": "BUY",
        "balance": Decimal("10000"),
        "holding_quantity": Decimal("0"),
        "holding_cost_basis": Decimal("0"),
        "quantity": Decimal("2"),
        "unit_price": Decimal("100"),
    }

    parameters.update(overrides)

    return calculate_trade(**parameters)


def test_first_purchase():

    result = calculate()

    assert result.total_amount == Decimal("200")
    assert result.cash_balance == Decimal("9800")
    assert result.holding_quantity == Decimal("2")
    assert result.holding_cost_basis == Decimal("200")
    assert result.realized_pnl == Decimal("0")


def test_additional_purchase():

    result = calculate(
        balance=Decimal("9800"),
        holding_quantity=Decimal("2"),
        holding_cost_basis=Decimal("200"),
        quantity=Decimal("3"),
        unit_price=Decimal("120"),
    )

    assert result.cash_balance == Decimal("9440")
    assert result.holding_quantity == Decimal("5")
    assert result.holding_cost_basis == Decimal("560")


def test_partial_sale():

    result = calculate(
        side="SELL",
        holding_quantity=Decimal("5"),
        holding_cost_basis=Decimal("560"),
        quantity=Decimal("2"),
        unit_price=Decimal("150"),
    )

    assert result.total_amount == Decimal("300")
    assert result.cash_balance == Decimal("10300")
    assert result.holding_quantity == Decimal("3")
    assert result.holding_cost_basis == Decimal("336")
    assert result.released_cost_basis == Decimal("224")
    assert result.realized_pnl == Decimal("76")


def test_complete_sale():

    result = calculate(
        side="SELL",
        holding_quantity=Decimal("5"),
        holding_cost_basis=Decimal("500"),
        quantity=Decimal("5"),
        unit_price=Decimal("120"),
    )

    assert result.cash_balance == Decimal("10600")
    assert result.holding_quantity == Decimal("0")
    assert result.holding_cost_basis == Decimal("0")
    assert result.realized_pnl == Decimal("100")


def test_realized_loss():

    result = calculate(
        side="SELL",
        holding_quantity=Decimal("2"),
        holding_cost_basis=Decimal("200"),
        quantity=Decimal("1"),
        unit_price=Decimal("70"),
    )

    assert result.realized_pnl == Decimal("-30")


def test_fractional_trade_rounding():

    result = calculate(
        quantity=Decimal("0.5"),
        unit_price=Decimal("0.00000001"),
    )

    assert result.total_amount == Decimal("0.00000001")


def test_insufficient_balance():

    with pytest.raises(
        TradeCalculationError,
        match="Insufficient wallet balance",
    ):
        calculate(
            balance=Decimal("100"),
            quantity=Decimal("2"),
        )


def test_overselling():

    with pytest.raises(
        TradeCalculationError,
        match="Insufficient asset quantity",
    ):
        calculate(
            side="SELL",
            holding_quantity=Decimal("1"),
            holding_cost_basis=Decimal("100"),
            quantity=Decimal("2"),
        )


def test_zero_rounded_transaction_rejected():

    with pytest.raises(TradeCalculationError):
        calculate(
            quantity=Decimal("0.00000001"),
            unit_price=Decimal("0.00000001"),
        )


def test_partial_sale_cost_precision_rejected():

    with pytest.raises(
        TradeCalculationError,
        match="cost basis precision",
    ):
        calculate(
            side="SELL",
            holding_quantity=Decimal("2"),
            holding_cost_basis=Decimal("0.00000001"),
            quantity=Decimal("1"),
        )


def test_wallet_overflow_rejected():

    with pytest.raises(TradeCalculationError):
        calculate(
            side="SELL",
            balance=Decimal(
                "9999999999999999.99999999"
            ),
            holding_quantity=Decimal("1"),
            holding_cost_basis=Decimal("100"),
            quantity=Decimal("1"),
        )


def test_inconsistent_holding_rejected():

    with pytest.raises(TradeCalculationError):
        calculate(
            holding_quantity=Decimal("2"),
            holding_cost_basis=Decimal("0"),
        )


@pytest.mark.parametrize(
    "overrides",
    [
        {"side": "TRANSFER"},
        {"quantity": Decimal("-1")},
        {"quantity": Decimal("0")},
        {"unit_price": Decimal("NaN")},
        {"quantity": Decimal("0.000000001")},
        {"unit_price": 100.0},
    ],
)
def test_invalid_trade_inputs(overrides):

    with pytest.raises(TradeCalculationError):
        calculate(**overrides)