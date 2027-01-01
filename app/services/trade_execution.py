"""
Atomic Paper Trade Execution

Updates wallets, holdings and the transaction
ledger inside a single database transaction.
"""

from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid5, NAMESPACE_URL

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.models import (
    User,
    Wallet,
    Asset,
    Holding,
    Transaction,
)

from app.services.price_cache import CachedQuote

from app.services.trade_pricing import (
    validate_execution_quote,
)

from app.services.trade_math import (
    ZERO,
    TradeCalculation,
    calculate_trade,
)


class TradeExecutionError(ValueError):
    """Trade execution failed."""


class DuplicateOrderError(TradeExecutionError):
    """Order has already been executed."""


@dataclass(frozen=True)
class ExecutionResult:
    """
    Immutable result of a successful paper trade.
    """

    transaction_id: UUID
    client_order_id: UUID
    asset_id: UUID
    symbol: str
    side: str
    quantity: Decimal
    unit_price: Decimal
    calculation: TradeCalculation
    created_at: datetime


def execute_trade(
    engine: Engine,
    *,
    user_id: UUID,
    asset_id: UUID,
    client_order_id: UUID,
    side: str,
    quantity: Decimal,
    expected_unit_price: Decimal,
    expected_market_date: date,
    cached_quote: CachedQuote,
) -> ExecutionResult:
    """
    Execute a virtual trade in an independent transaction.

    The caller must supply an authenticated user ID
    and a server-obtained market quote.
    """

    # Own the transaction and guarantee rollback on failure.
    with Session(engine) as db, db.begin():

        # Verify that the user is still active.
        user = db.scalar(
            select(User)
            .where(
                User.id == user_id,
                User.is_active.is_(True),
            )
            .with_for_update(read=True)
        )

        if user is None:
            raise TradeExecutionError(
                "Active user account not found."
            )

        # Serialize transactions for the same wallet.
        wallet = db.scalar(
            select(Wallet)
            .where(Wallet.user_id == user_id)
            .with_for_update()
        )

        if wallet is None:
            raise TradeExecutionError(
                "Wallet not found."
            )

        # Derive a stable transaction ID for each wallet/order.
        transaction_id = uuid5(
            NAMESPACE_URL,
            f"trade.uzee:order:{wallet.id}:{client_order_id}",
        )

        # Prevent repeated execution of an existing order.
        if db.get(Transaction, transaction_id) is not None:
            raise DuplicateOrderError(
                "This order has already been executed."
            )

        # Verify the selected asset.
        asset = db.scalar(
            select(Asset)
            .where(
                Asset.id == asset_id,
                Asset.is_active.is_(True),
            )
            .with_for_update(read=True)
        )

        if asset is None:
            raise TradeExecutionError(
                "Active market asset not found."
            )

        # Verify wallet and asset currency compatibility.
        if (
            wallet.currency != "USD"
            or asset.quote_currency != wallet.currency
        ):
            raise TradeExecutionError(
                "Asset and wallet currency mismatch."
            )

        # Reject ambiguous provider symbol mappings.
        matching_assets = db.scalars(
            select(Asset.id)
            .where(
                Asset.symbol == asset.symbol,
                Asset.asset_type == asset.asset_type,
                Asset.is_active.is_(True),
            )
            .limit(2)
        ).all()

        if len(matching_assets) != 1:
            raise TradeExecutionError(
                "Ambiguous market asset symbol."
            )

        # Revalidate the quote after acquiring the wallet lock.
        unit_price = validate_execution_quote(
            cached_quote,
            symbol=asset.symbol,
            asset_type=asset.asset_type,
            expected_unit_price=expected_unit_price,
            expected_market_date=expected_market_date,
        )

        # Lock the holding after locking its wallet.
        holding = db.scalar(
            select(Holding)
            .where(
                Holding.wallet_id == wallet.id,
                Holding.asset_id == asset.id,
            )
            .with_for_update()
        )

        # Calculate the financial impact of the trade.
        calculation = calculate_trade(
            side=side,
            balance=wallet.balance,
            holding_quantity=(
                holding.quantity
                if holding is not None
                else ZERO
            ),
            holding_cost_basis=(
                holding.cost_basis
                if holding is not None
                else ZERO
            ),
            quantity=quantity,
            unit_price=unit_price,
        )

        # Apply wallet balance changes.
        wallet.balance = calculation.cash_balance

        # Create or update the asset holding.
        if holding is None:

            holding = Holding(
                wallet_id=wallet.id,
                asset_id=asset.id,
                quantity=calculation.holding_quantity,
                cost_basis=calculation.holding_cost_basis,
            )

            db.add(holding)

        else:

            holding.quantity = (
                calculation.holding_quantity
            )

            holding.cost_basis = (
                calculation.holding_cost_basis
            )

        # Persist wallet and holding changes inside
        # the current database transaction.
        db.flush()

        # Record an immutable financial transaction.
        ledger_entry = Transaction(
            id=transaction_id,
            wallet_id=wallet.id,
            asset_id=asset.id,
            transaction_type=side,
            quantity=quantity,
            unit_price=unit_price,
            total_amount=calculation.total_amount,
        )

        db.add(ledger_entry)

        # Detect database constraint failures before returning.
        db.flush()

        # Retrieve the database-generated transaction timestamp.
        db.refresh(
            ledger_entry,
            attribute_names=["created_at"],
        )

        created_at = ledger_entry.created_at

        # SQLite test timestamps may not include timezone data.
        # Normalize all returned timestamps to UTC.
        if created_at.tzinfo is None:
            created_at = created_at.replace(
                tzinfo=timezone.utc
            )
        else:
            created_at = created_at.astimezone(
                timezone.utc
            )

        # Capture the complete trade result before
        # closing the database session.
        result = ExecutionResult(
            transaction_id=transaction_id,
            client_order_id=client_order_id,
            asset_id=asset.id,
            symbol=asset.symbol,
            side=side,
            quantity=quantity,
            unit_price=unit_price,
            calculation=calculation,
            created_at=created_at,
        )

    # Return only after the transaction commits successfully.
    return result