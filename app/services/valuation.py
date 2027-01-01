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


@dataclass(frozen=True)
class HoldingValuationInput:

    quantity: Decimal
    cost_basis: Decimal
    market_price: Decimal | None


@dataclass(frozen=True)
class PortfolioValuation:

    cash_balance: Decimal
    invested_cost: Decimal

    priced_holdings: int
    unpriced_holdings: int

    priced_market_value: Decimal

    market_value: Decimal | None
    total_portfolio_value: Decimal | None

    unrealized_pnl: Decimal | None
    unrealized_return_percentage: Decimal | None


def calculate_portfolio_valuation(
    *,
    cash_balance: Decimal,
    holdings: list[HoldingValuationInput],
) -> PortfolioValuation:
    """
    Calculate aggregate portfolio valuation.

    Missing market quotes must never be treated as zero.
    """

    if (
        not isinstance(cash_balance, Decimal)
        or not cash_balance.is_finite()
        or cash_balance < 0
    ):
        raise ValuationError(
            "Invalid cash balance."
        )

    with localcontext() as context:

        context.prec = 80

        invested_cost = Decimal("0")
        priced_market_value = Decimal("0")
        unrealized_pnl = Decimal("0")

        priced_holdings = 0
        unpriced_holdings = 0

        for holding in holdings:

            for value in (
                holding.quantity,
                holding.cost_basis,
            ):

                if (
                    not isinstance(value, Decimal)
                    or not value.is_finite()
                    or value <= 0
                ):
                    raise ValuationError(
                        "Invalid portfolio holding."
                    )

            invested_cost += holding.cost_basis

            if holding.market_price is None:

                unpriced_holdings += 1

                continue

            valuation = calculate_holding_valuation(
                quantity=holding.quantity,
                cost_basis=holding.cost_basis,
                market_price=holding.market_price,
            )

            priced_market_value += valuation.market_value

            unrealized_pnl += valuation.unrealized_pnl

            priced_holdings += 1

        # Never present incomplete valuations as full totals.
        if unpriced_holdings:

            return PortfolioValuation(
                cash_balance=cash_balance,
                invested_cost=invested_cost,
                priced_holdings=priced_holdings,
                unpriced_holdings=unpriced_holdings,
                priced_market_value=priced_market_value,
                market_value=None,
                total_portfolio_value=None,
                unrealized_pnl=None,
                unrealized_return_percentage=None,
            )

        return_percentage = None

        if invested_cost > 0:

            return_percentage = (
                unrealized_pnl
                / invested_cost
                * Decimal("100")
            ).quantize(
                PERCENT_SCALE,
                rounding=ROUND_HALF_UP,
            )

        return PortfolioValuation(
            cash_balance=cash_balance,
            invested_cost=invested_cost,
            priced_holdings=priced_holdings,
            unpriced_holdings=0,
            priced_market_value=priced_market_value,
            market_value=priced_market_value,
            total_portfolio_value=(
                cash_balance + priced_market_value
            ),
            unrealized_pnl=unrealized_pnl,
            unrealized_return_percentage=return_percentage,
        )
