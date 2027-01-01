"""
Paper Trading API Tests

Verifies authenticated trade execution, financial integrity,
account isolation and rejection of invalid market orders.
"""

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import app

from app.models import (
    Asset,
    Wallet,
    Holding,
    Transaction,
)

from app.services.pricing import (
    PriceQuote,
    PricingError,
)

from app.services.price_cache import (
    CachedQuote,
    get_price_cache,
)

from tests.test_login import (
    auth_environment,
    login_user,
)


class FakePriceCache:
    """
    Predictable market quotes without external API requests.
    """

    def __init__(self):

        self.price = Decimal("100")
        self.cache_status = "PROVIDER"
        self.unavailable = False
        self.calls = 0

    async def get_quote(self, symbol, asset_type):

        self.calls += 1

        if self.unavailable:
            raise PricingError("Test provider unavailable.")

        now = datetime.now(timezone.utc)

        return CachedQuote(
            quote=PriceQuote(
                symbol=symbol,
                asset_type=asset_type,
                price=self.price,
                currency="USD",
                provider="Test Provider",
                data_type="END_OF_DAY",
                market_date=now.date(),
                market_timestamp=None,
                fetched_at=now,
            ),
            cache_status=self.cache_status,
        )


@pytest.fixture
def trade_api_environment(auth_environment):
    """
    Prepare an isolated authenticated trading account.
    """

    client, engine, _ = auth_environment

    token = login_user(client)

    with Session(engine) as db, db.begin():

        wallet = db.scalars(
            select(Wallet)
        ).one()

        asset = Asset(
            symbol="AAPL",
            name="Apple Inc.",
            asset_type="STOCK",
            exchange="NASDAQ",
        )

        db.add(asset)
        db.flush()

        wallet_id = wallet.id
        asset_id = asset.id

    cache = FakePriceCache()

    app.dependency_overrides[get_price_cache] = (
        lambda: cache
    )

    try:

        yield {
            "client": client,
            "engine": engine,
            "wallet_id": wallet_id,
            "asset_id": asset_id,
            "cache": cache,
            "headers": {
                "Authorization": f"Bearer {token}"
            },
        }

    finally:

        app.dependency_overrides.pop(
            get_price_cache,
            None,
        )


def order_data(environment, **overrides):
    """
    Generate a valid virtual market order.
    """

    data = {
        "asset_id": str(environment["asset_id"]),
        "client_order_id": str(uuid4()),
        "side": "BUY",
        "quantity": "2",
        "expected_unit_price": "100",
        "expected_market_date": (
            datetime.now(timezone.utc).date().isoformat()
        ),
    }

    data.update(overrides)

    return data


def submit_order(environment, **overrides):
    """
    Submit an authenticated order request.
    """

    return environment["client"].post(
        "/trades",
        json=order_data(environment, **overrides),
        headers=environment["headers"],
    )


def financial_state(environment):
    """
    Read committed wallet, holding and transaction data.
    """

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

        transactions = db.scalars(
            select(Transaction).where(
                Transaction.wallet_id == wallet.id
            )
        ).all()

        return (
            wallet.balance,
            holding.quantity if holding else Decimal("0"),
            holding.cost_basis if holding else Decimal("0"),
            len(transactions),
        )


def test_buy_and_sell(trade_api_environment):

    environment = trade_api_environment

    buy = submit_order(environment)

    assert buy.status_code == 201, buy.text

    body = buy.json()

    assert body["side"] == "BUY"
    assert body["symbol"] == "AAPL"
    assert body["currency"] == "USD"
    assert body["price_provider"] == "Test Provider"
    assert body["transaction_id"]
    assert body["created_at"]

    timestamp = datetime.fromisoformat(
        body["created_at"].replace("Z", "+00:00")
    )

    assert timestamp.utcoffset() is not None

    assert Decimal(body["total_amount"]) == Decimal("200")
    assert Decimal(body["cash_balance"]) == Decimal("9800")

    assert Decimal(body["holding_quantity"]) == Decimal("2")

    assert buy.headers["Cache-Control"] == "no-store"

    assert financial_state(environment) == (
        Decimal("9800"),
        Decimal("2"),
        Decimal("200"),
        2,
    )

    sell = submit_order(
        environment,
        side="SELL",
        quantity="1",
    )

    assert sell.status_code == 201, sell.text

    assert Decimal(
        sell.json()["cash_balance"]
    ) == Decimal("9900")

    assert financial_state(environment) == (
        Decimal("9900"),
        Decimal("1"),
        Decimal("100"),
        3,
    )


def test_duplicate_order(trade_api_environment):

    environment = trade_api_environment
    order_id = str(uuid4())

    first = submit_order(
        environment,
        client_order_id=order_id,
    )

    assert first.status_code == 201

    before = financial_state(environment)

    duplicate = submit_order(
        environment,
        client_order_id=order_id,
    )

    assert duplicate.status_code == 409

    assert financial_state(environment) == before


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer invalid-token"},
    ],
)
def test_authentication_required(
    trade_api_environment,
    headers,
):

    environment = trade_api_environment

    before = financial_state(environment)

    response = environment["client"].post(
        "/trades",
        json=order_data(environment),
        headers=headers,
    )

    assert response.status_code == 401
    assert environment["cache"].calls == 0
    assert financial_state(environment) == before


@pytest.mark.parametrize(
    "overrides,expected_status",
    [
        ({"quantity": "0"}, 422),
        ({"user_id": str(uuid4())}, 422),
        ({"asset_id": str(uuid4())}, 404),
        ({"quantity": "101"}, 409),
        ({"side": "SELL"}, 409),
        ({"expected_unit_price": "99"}, 409),
    ],
)
def test_invalid_order_rejected(
    trade_api_environment,
    overrides,
    expected_status,
):

    environment = trade_api_environment

    before = financial_state(environment)

    response = submit_order(
        environment,
        **overrides,
    )

    assert response.status_code == expected_status, response.text
    assert financial_state(environment) == before


def test_stale_price_rejected(trade_api_environment):

    environment = trade_api_environment

    environment["cache"].cache_status = "STALE"

    before = financial_state(environment)

    response = submit_order(environment)

    assert response.status_code == 503
    assert financial_state(environment) == before


def test_unavailable_price_rejected(
    trade_api_environment,
):

    environment = trade_api_environment

    environment["cache"].unavailable = True

    before = financial_state(environment)

    response = submit_order(environment)

    assert response.status_code == 503
    assert financial_state(environment) == before


def test_trade_account_isolation(trade_api_environment):

    environment = trade_api_environment
    client = environment["client"]

    first_order = submit_order(environment)

    assert first_order.status_code == 201

    first_account_state = financial_state(environment)

    second_email = f"{uuid4()}@example.com"
    second_password = "Second-Test-Password-2027!"

    registration = client.post(
        "/auth/register",
        json={
            "full_name": "Second Trader",
            "email": second_email,
            "password": second_password,
        },
    )

    assert registration.status_code == 201, registration.text

    login = client.post(
        "/auth/login",
        json={
            "email": second_email,
            "password": second_password,
        },
    )

    assert login.status_code == 200

    second_headers = {
        "Authorization": (
            f"Bearer {login.json()['access_token']}"
        )
    }

    # The second account cannot sell the first account's assets.
    response = client.post(
        "/trades",
        json=order_data(
            environment,
            side="SELL",
            quantity="1",
        ),
        headers=second_headers,
    )

    assert response.status_code == 409

    assert financial_state(environment) == first_account_state

    # The second user can independently purchase the asset.
    second_buy = client.post(
        "/trades",
        json=order_data(environment),
        headers=second_headers,
    )

    assert second_buy.status_code == 201

    assert Decimal(
        second_buy.json()["cash_balance"]
    ) == Decimal("9800")

    assert financial_state(environment) == first_account_state