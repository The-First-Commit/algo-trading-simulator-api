"""
Portfolio Valuation API Tests

Verify accurate valuation, missing price protection,
account isolation and read-only financial behaviour.
"""

from decimal import Decimal
from uuid import uuid4

import pytest

from sqlalchemy.orm import Session

from app.models import Asset
from app.services.pricing import PricingError

from tests.test_login import auth_environment

from tests.test_trades_api import (
    trade_api_environment,
    submit_order,
    financial_state,
)


def get_valuation(environment):

    return environment["client"].get(
        "/portfolio/valuation",
        headers=environment["headers"],
    )


def test_cash_only_valuation(trade_api_environment):

    environment = trade_api_environment

    response = get_valuation(environment)

    assert response.status_code == 200

    body = response.json()

    assert body["valuation_status"] == "COMPLETE"

    assert Decimal(
        body["total_portfolio_value"]
    ) == Decimal("10000")

    assert Decimal(
        body["unrealized_pnl"]
    ) == Decimal("0")

    assert body["holdings"] == []

    assert environment["cache"].calls == 0


@pytest.mark.parametrize(
    "price,expected_value,expected_pnl",
    [
        ("120", "10040", "40"),
        ("80", "9960", "-40"),
    ],
)
def test_portfolio_market_valuation(
    trade_api_environment,
    price,
    expected_value,
    expected_pnl,
):

    environment = trade_api_environment

    buy = submit_order(environment)

    assert buy.status_code == 201

    before = financial_state(environment)

    environment["cache"].price = Decimal(price)

    response = get_valuation(environment)

    assert response.status_code == 200

    body = response.json()

    assert body["valuation_status"] == "COMPLETE"

    assert Decimal(
        body["total_portfolio_value"]
    ) == Decimal(expected_value)

    assert Decimal(
        body["unrealized_pnl"]
    ) == Decimal(expected_pnl)

    assert body["priced_holdings"] == 1
    assert body["unpriced_holdings"] == 0

    assert body["holdings"][0]["price_status"] == (
        "AVAILABLE"
    )

    assert response.headers["Cache-Control"] == "no-store"

    # Valuation must not modify financial records.
    assert financial_state(environment) == before


@pytest.mark.parametrize(
    "failure_type",
    ["STALE", "UNAVAILABLE"],
)
def test_missing_market_quote(
    trade_api_environment,
    failure_type,
):

    environment = trade_api_environment

    buy = submit_order(environment)

    assert buy.status_code == 201

    before = financial_state(environment)

    if failure_type == "STALE":

        environment["cache"].cache_status = "STALE"

    else:

        environment["cache"].unavailable = True

    response = get_valuation(environment)

    assert response.status_code == 200

    body = response.json()

    assert body["valuation_status"] == "UNAVAILABLE"

    assert body["market_value"] is None
    assert body["total_portfolio_value"] is None
    assert body["unrealized_pnl"] is None

    assert body["priced_holdings"] == 0
    assert body["unpriced_holdings"] == 1

    assert body["holdings"][0]["price_status"] == (
        "UNAVAILABLE"
    )

    assert financial_state(environment) == before


def test_partial_portfolio_valuation(
    trade_api_environment,
    monkeypatch,
):

    environment = trade_api_environment

    first_buy = submit_order(environment)

    assert first_buy.status_code == 201

    # Create a second market asset.
    with Session(
        environment["engine"]
    ) as db, db.begin():

        asset = Asset(
            symbol="MSFT",
            name="Microsoft Corporation",
            asset_type="STOCK",
            exchange="NASDAQ",
        )

        db.add(asset)
        db.flush()

        second_asset_id = str(asset.id)

    second_buy = submit_order(
        environment,
        asset_id=second_asset_id,
    )

    assert second_buy.status_code == 201

    cache = environment["cache"]

    original_get_quote = cache.get_quote

    cache.price = Decimal("120")

    async def selective_quote(symbol, asset_type):

        if symbol == "MSFT":

            raise PricingError(
                "Test quote unavailable."
            )

        return await original_get_quote(
            symbol,
            asset_type,
        )

    monkeypatch.setattr(
        cache,
        "get_quote",
        selective_quote,
    )

    response = get_valuation(environment)

    assert response.status_code == 200

    body = response.json()

    assert body["valuation_status"] == "PARTIAL"

    assert body["priced_holdings"] == 1
    assert body["unpriced_holdings"] == 1

    assert Decimal(
        body["invested_cost"]
    ) == Decimal("400")

    assert Decimal(
        body["priced_market_value"]
    ) == Decimal("240")

    assert body["total_portfolio_value"] is None

    assert body["unrealized_pnl"] is None


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer invalid-token"},
    ],
)
def test_valuation_requires_authentication(
    trade_api_environment,
    headers,
):

    environment = trade_api_environment

    response = environment["client"].get(
        "/portfolio/valuation",
        headers=headers,
    )

    assert response.status_code == 401

    assert environment["cache"].calls == 0


def test_valuation_account_isolation(
    trade_api_environment,
):

    environment = trade_api_environment
    client = environment["client"]

    buy = submit_order(environment)

    assert buy.status_code == 201

    email = f"{uuid4()}@example.com"

    password = "Valuation-Test-Password-2027!"

    registration = client.post(
        "/auth/register",
        json={
            "full_name": "Second Portfolio User",
            "email": email,
            "password": password,
        },
    )

    assert registration.status_code == 201

    login = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": password,
        },
    )

    assert login.status_code == 200

    token = login.json()["access_token"]

    response = client.get(
        "/portfolio/valuation",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200

    body = response.json()

    assert body["holdings"] == []

    assert Decimal(
        body["total_portfolio_value"]
    ) == Decimal("10000")

    first_account = get_valuation(environment)

    assert first_account.status_code == 200

    assert len(
        first_account.json()["holdings"]
    ) == 1