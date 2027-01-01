"""
Atomic Trade Execution Tests
"""

from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from sqlalchemy import select, func, event
from sqlalchemy.orm import Session


from app.models import (
    Asset,
    Wallet,
    Holding,
    Transaction,
)

from app.services.pricing import PriceQuote
from app.services.price_cache import CachedQuote

from app.services.trade_pricing import TradePriceError
from app.services.trade_math import TradeCalculationError

from app.services.trade_execution import (
    execute_trade,
    TradeExecutionError,
    DuplicateOrderError,
)

from tests.test_registration import (
    registration_environment,
    registration_data,
)


@pytest.fixture
def trading_environment(registration_environment):

    client, engine = registration_environment

    response = client.post(
        "/auth/register",
        json=registration_data(),
    )

    assert response.status_code == 201

    body = response.json()

    user_id = UUID(body["user"]["id"])
    wallet_id = UUID(body["wallet"]["id"])

    with Session(engine) as db, db.begin():

        asset = Asset(
            symbol="AAPL",
            name="Apple Inc.",
            asset_type="STOCK",
            exchange="NASDAQ",
        )

        db.add(asset)
        db.flush()

        asset_id = asset.id

    return {
        "engine": engine,
        "user_id": user_id,
        "wallet_id": wallet_id,
        "asset_id": asset_id,
    }


def perform_trade(environment, **overrides):

    now = datetime.now(timezone.utc)

    quote = PriceQuote(
        symbol="AAPL",
        asset_type="STOCK",
        price=Decimal("100"),
        currency="USD",
        provider="Alpha Vantage",
        data_type="END_OF_DAY",
        market_date=now.date(),
        market_timestamp=None,
        fetched_at=now,
    )

    parameters = {
        "user_id": environment["user_id"],
        "asset_id": environment["asset_id"],
        "client_order_id": uuid4(),
        "side": "BUY",
        "quantity": Decimal("2"),
        "expected_unit_price": Decimal("100"),
        "expected_market_date": now.date(),
        "cached_quote": CachedQuote(
            quote=quote,
            cache_status="PROVIDER",
        ),
    }

    parameters.update(overrides)

    return execute_trade(
        environment["engine"],
        **parameters,
    )


def read_financial_state(environment):

    with Session(environment["engine"]) as db:

        wallet = db.get(
            Wallet,
            environment["wallet_id"],
        )

        holding = db.scalar(
            select(Holding).where(
                Holding.wallet_id == wallet.id,
                Holding.asset_id == environment["asset_id"],
            )
        )

        count = db.scalar(
            select(func.count())
            .select_from(Transaction)
            .where(
                Transaction.wallet_id == wallet.id
            )
        )

        return (
            wallet.balance,
            holding.quantity if holding else Decimal("0"),
            holding.cost_basis if holding else Decimal("0"),
            count,
        )


def test_atomic_buy(trading_environment):

    result = perform_trade(trading_environment)

    assert read_financial_state(trading_environment) == (
        Decimal("9800"),
        Decimal("2"),
        Decimal("200"),
        2,
    )

    with Session(trading_environment["engine"]) as db:

        transaction = db.get(
            Transaction,
            result.transaction_id,
        )

        assert transaction.transaction_type == "BUY"
        assert transaction.total_amount == Decimal("200")


def test_atomic_sell(trading_environment):

    perform_trade(trading_environment)

    perform_trade(
        trading_environment,
        side="SELL",
        quantity=Decimal("1"),
    )

    assert read_financial_state(trading_environment) == (
        Decimal("9900"),
        Decimal("1"),
        Decimal("100"),
        3,
    )


def test_full_sale(trading_environment):

    perform_trade(trading_environment)

    perform_trade(
        trading_environment,
        side="SELL",
        quantity=Decimal("2"),
    )

    assert read_financial_state(trading_environment) == (
        Decimal("10000"),
        Decimal("0"),
        Decimal("0"),
        3,
    )


def test_duplicate_order_rejected(trading_environment):

    order_id = uuid4()

    perform_trade(
        trading_environment,
        client_order_id=order_id,
    )

    before = read_financial_state(trading_environment)

    with pytest.raises(DuplicateOrderError):

        perform_trade(
            trading_environment,
            client_order_id=order_id,
        )

    assert read_financial_state(trading_environment) == before


def test_insufficient_balance_no_changes(trading_environment):

    before = read_financial_state(trading_environment)

    with pytest.raises(TradeCalculationError):

        perform_trade(
            trading_environment,
            quantity=Decimal("101"),
        )

    assert read_financial_state(trading_environment) == before


def test_overselling_no_changes(trading_environment):

    perform_trade(trading_environment)

    before = read_financial_state(trading_environment)

    with pytest.raises(TradeCalculationError):

        perform_trade(
            trading_environment,
            side="SELL",
            quantity=Decimal("3"),
        )

    assert read_financial_state(trading_environment) == before


def test_changed_price_no_changes(trading_environment):

    before = read_financial_state(trading_environment)

    with pytest.raises(TradePriceError):

        perform_trade(
            trading_environment,
            expected_unit_price=Decimal("99"),
        )

    assert read_financial_state(trading_environment) == before


def test_unknown_asset_rejected(trading_environment):

    before = read_financial_state(trading_environment)

    with pytest.raises(TradeExecutionError):

        perform_trade(
            trading_environment,
            asset_id=uuid4(),
        )

    assert read_financial_state(trading_environment) == before


def test_ledger_failure_rolls_back(trading_environment):

    before = read_financial_state(trading_environment)

    def force_failure(*args):
        raise RuntimeError("Forced ledger failure")

    event.listen(
        Transaction,
        "before_insert",
        force_failure,
    )

    try:

        with pytest.raises(
            RuntimeError,
            match="Forced ledger failure",
        ):
            perform_trade(trading_environment)

    finally:

        event.remove(
            Transaction,
            "before_insert",
            force_failure,
        )

    assert read_financial_state(trading_environment) == before