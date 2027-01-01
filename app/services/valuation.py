"""
Portfolio Valuation Service

Calculates market value, unrealized profit and loss,
and investment returns using precise Decimal arithmetic.
"""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext


MONEY_SCALE = Decimal("0.00000001")
PERCENT_SCALE = Decimal("0.01")


class ValuationError(ValueError):
    """Invalid portfolio valuation input."""


@dataclass(frozen=True)
class HoldingValuation:

    quantity: Decimal
    cost_basis: Decimal
    market_price: Decimal

    market_value: Decimal
    unrealized_pnl: Decimal
    return_percentage: Decimal


def calculate_holding_valuation(
    *,
    quantity: Decimal,
    cost_basis: Decimal,
    market_price: Decimal,
) -> HoldingValuation:
    """
    Calculate the current value and unrealized return
    of a virtual portfolio holding.
    """

    values = (
        quantity,
        cost_basis,
        market_price,
    )

    for value in values:

        if (
            not isinstance(value, Decimal)
            or not value.is_finite()
            or value <= 0
        ):
            raise ValuationError(
                "Valuation inputs must be positive financial amounts."
            )

    with localcontext() as context:

        context.prec = 80

        try:

            market_value = (
                quantity * market_price
            ).quantize(
                MONEY_SCALE,
                rounding=ROUND_HALF_UP,
            )

            unrealized_pnl = (
                market_value - cost_basis
            ).quantize(
                MONEY_SCALE,
                rounding=ROUND_HALF_UP,
            )

            return_percentage = (
                unrealized_pnl
                / cost_basis
                * Decimal("100")
            ).quantize(
                PERCENT_SCALE,
                rounding=ROUND_HALF_UP,
            )

        except ArithmeticError:

            raise ValuationError(
                "Unsupported financial amount."
            ) from None

        return HoldingValuation(
            quantity=quantity,
            cost_basis=cost_basis,
            market_price=market_price,
            market_value=market_value,
            unrealized_pnl=unrealized_pnl,
            return_percentage=return_percentage,
        )