"""
Financial Trade Calculation Engine

Calculates virtual BUY and SELL transactions
using exact decimal arithmetic.
"""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext


SCALE = Decimal("0.00000001")

MAX_VALUE = Decimal(
    "9999999999999999.99999999"
)

ZERO = Decimal("0.00000000")


class TradeCalculationError(ValueError):
    """Invalid financial transaction."""


@dataclass(frozen=True)
class TradeCalculation:
    """Calculated financial state after execution."""

    total_amount: Decimal
    cash_balance: Decimal
    holding_quantity: Decimal
    holding_cost_basis: Decimal
    released_cost_basis: Decimal
    realized_pnl: Decimal


def round_amount(value: Decimal) -> Decimal:
    """Round to eight decimal places."""

    with localcontext() as context:

        context.prec = 80

        return value.quantize(
            SCALE,
            rounding=ROUND_HALF_UP,
        )


def validate_amount(
    value: Decimal,
    *,
    allow_zero: bool = False,
) -> Decimal:
    """Validate financial values against database limits."""

    if (
        not isinstance(value, Decimal)
        or not value.is_finite()
        or value < ZERO
        or value > MAX_VALUE
    ):
        raise TradeCalculationError(
            "Invalid financial amount."
        )

    if not allow_zero and value == ZERO:
        raise TradeCalculationError(
            "Amount must be greater than zero."
        )

    if round_amount(value) != value:
        raise TradeCalculationError(
            "Amount exceeds supported decimal precision."
        )

    return value


def calculate_trade(
    *,
    side: str,
    balance: Decimal,
    holding_quantity: Decimal,
    holding_cost_basis: Decimal,
    quantity: Decimal,
    unit_price: Decimal,
) -> TradeCalculation:
    """
    Calculate a trade without modifying the database.

    Uses weighted average acquisition cost and
    validates all resulting financial values.
    """

    if side not in ("BUY", "SELL"):
        raise TradeCalculationError(
            "Unsupported transaction side."
        )

    with localcontext() as context:

        context.prec = 80

        balance = validate_amount(
            balance,
            allow_zero=True,
        )

        holding_quantity = validate_amount(
            holding_quantity,
            allow_zero=True,
        )

        holding_cost_basis = validate_amount(
            holding_cost_basis,
            allow_zero=True,
        )

        quantity = validate_amount(quantity)
        unit_price = validate_amount(unit_price)

        # Match database holding integrity constraints.
        if (
            (holding_quantity == ZERO)
            != (holding_cost_basis == ZERO)
        ):
            raise TradeCalculationError(
                "Existing holding has inconsistent cost basis."
            )

        total = round_amount(
            quantity * unit_price
        )

        validate_amount(total)

        released_cost = ZERO
        realized_pnl = ZERO

        if side == "BUY":

            if total > balance:
                raise TradeCalculationError(
                    "Insufficient wallet balance."
                )

            new_balance = balance - total

            new_quantity = (
                holding_quantity + quantity
            )

            new_cost_basis = (
                holding_cost_basis + total
            )

        else:

            if quantity > holding_quantity:
                raise TradeCalculationError(
                    "Insufficient asset quantity."
                )

            new_balance = balance + total

            new_quantity = (
                holding_quantity - quantity
            )

            # Full sale releases the entire remaining cost.
            if new_quantity == ZERO:

                released_cost = holding_cost_basis

                new_cost_basis = ZERO

            else:

                # Partial sale uses weighted average cost.
                released_cost = round_amount(
                    holding_cost_basis
                    * quantity
                    / holding_quantity
                )

                new_cost_basis = (
                    holding_cost_basis - released_cost
                )

                # Prevent invalid cost basis after rounding.
                if (
                    released_cost == ZERO
                    or new_cost_basis <= ZERO
                ):
                    raise TradeCalculationError(
                        "Partial sale exceeds supported "
                        "cost basis precision."
                    )

            realized_pnl = total - released_cost

        # Verify resulting values fit database constraints.
        validate_amount(
            new_balance,
            allow_zero=True,
        )

        validate_amount(
            new_quantity,
            allow_zero=True,
        )

        validate_amount(
            new_cost_basis,
            allow_zero=True,
        )

        return TradeCalculation(
            total_amount=total,
            cash_balance=round_amount(new_balance),
            holding_quantity=round_amount(new_quantity),
            holding_cost_basis=round_amount(new_cost_basis),
            released_cost_basis=round_amount(released_cost),
            realized_pnl=round_amount(realized_pnl),
        )