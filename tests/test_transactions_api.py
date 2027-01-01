"""
Transaction History API Tests

Verifies immutable ledger history, financial amounts,
authentication, filtering, pagination and account isolation.
"""

from datetime import datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from tests.test_login import auth_environment

from tests.test_trades_api import (
    trade_api_environment,
    submit_order,
)


def get_history(environment, params=None):
    """
    Retrieve authenticated transaction history.
    """

    return environment["client"].get(
        "/transactions",
        headers=environment["headers"],
        params=params or {},
    )


def create_trade_history(environment):
    """
    Create a deterministic BUY and SELL history.
    """

    buy = submit_order(
        environment,
        quantity="2",
    )

    assert buy.status_code == 201, buy.text

    sell = submit_order(
        environment,
        side="SELL",
        quantity="1",
    )

    assert sell.status_code == 201, sell.text

    return buy.json(), sell.json()


def test_initial_credit_history(trade_api_environment):

    response = get_history(trade_api_environment)

    assert response.status_code == 200

    body = response.json()

    assert len(body["items"]) == 1
    assert body["has_more"] is False

    credit = body["items"][0]

    assert credit["transaction_type"] == "INITIAL_CREDIT"

    assert Decimal(
        credit["total_amount"]
    ) == Decimal("10000")

    assert Decimal(
        credit["cash_delta"]
    ) == Decimal("10000")

    assert credit["asset_id"] is None
    assert credit["quantity"] is None
    assert credit["unit_price"] is None
    assert credit["currency"] == "USD"

    assert response.headers["Cache-Control"] == "no-store"


def test_buy_and_sell_history(trade_api_environment):

    environment = trade_api_environment

    buy, sell = create_trade_history(environment)

    response = get_history(environment)

    assert response.status_code == 200

    items = response.json()["items"]

    assert len(items) == 3

    history = {
        item["transaction_type"]: item
        for item in items
    }

    assert history["BUY"]["transaction_id"] == (
        buy["transaction_id"]
    )

    assert history["SELL"]["transaction_id"] == (
        sell["transaction_id"]
    )

    assert history["BUY"]["symbol"] == "AAPL"

    assert Decimal(
        history["BUY"]["cash_delta"]
    ) == Decimal("-200")

    assert Decimal(
        history["SELL"]["cash_delta"]
    ) == Decimal("100")

    balance = sum(
        Decimal(item["cash_delta"])
        for item in items
    )

    assert balance == Decimal("9900")

    for item in items:

        timestamp = datetime.fromisoformat(
            item["created_at"].replace(
                "Z",
                "+00:00",
            )
        )

        assert timestamp.utcoffset() is not None


@pytest.mark.parametrize(
    "transaction_type",
    [
        "INITIAL_CREDIT",
        "BUY",
        "SELL",
    ],
)
def test_transaction_type_filter(
    trade_api_environment,
    transaction_type,
):

    environment = trade_api_environment

    create_trade_history(environment)

    response = get_history(
        environment,
        params={
            "transaction_type": transaction_type
        },
    )

    assert response.status_code == 200

    items = response.json()["items"]

    assert len(items) == 1

    assert items[0]["transaction_type"] == (
        transaction_type
    )


def test_transaction_pagination(
    trade_api_environment,
):

    environment = trade_api_environment

    create_trade_history(environment)

    full_response = get_history(environment)

    assert full_response.status_code == 200

    full_history = full_response.json()["items"]

    first_page = get_history(
        environment,
        params={
            "limit": 2,
            "offset": 0,
        },
    )

    assert first_page.status_code == 200

    first = first_page.json()

    assert len(first["items"]) == 2
    assert first["has_more"] is True

    second_page = get_history(
        environment,
        params={
            "limit": 2,
            "offset": 2,
        },
    )

    assert second_page.status_code == 200

    second = second_page.json()

    assert len(second["items"]) == 1
    assert second["has_more"] is False

    assert (
        first["items"] + second["items"]
    ) == full_history

    assert len({
        item["transaction_id"]
        for item in full_history
    }) == 3


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {
            "Authorization": "Bearer invalid-token"
        },
    ],
)
def test_transaction_authentication_required(
    trade_api_environment,
    headers,
):

    response = trade_api_environment["client"].get(
        "/transactions",
        headers=headers,
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"transaction_type": "INVALID"},
    ],
)
def test_invalid_transaction_filters(
    trade_api_environment,
    params,
):

    response = get_history(
        trade_api_environment,
        params=params,
    )

    assert response.status_code == 422


def test_transaction_account_isolation(
    trade_api_environment,
):

    environment = trade_api_environment
    client = environment["client"]

    create_trade_history(environment)

    first_response = get_history(environment)

    assert first_response.status_code == 200

    first_items = (
        first_response.json()["items"]
    )

    assert len(first_items) == 3

    email = f"{uuid4()}@example.com"

    password = "Transaction-Test-Password-2027!"

    registration = client.post(
        "/auth/register",
        json={
            "full_name": "Second Ledger User",
            "email": email,
            "password": password,
        },
    )

    assert registration.status_code == 201, registration.text

    login = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": password,
        },
    )

    assert login.status_code == 200

    second_token = login.json()["access_token"]

    second_response = client.get(
        "/transactions",
        headers={
            "Authorization": f"Bearer {second_token}"
        },
    )

    assert second_response.status_code == 200

    second_items = second_response.json()["items"]

    # A new user must only see their own initial credit.
    assert len(second_items) == 1

    assert (
        second_items[0]["transaction_type"]
        == "INITIAL_CREDIT"
    )

    first_ids = {
        item["transaction_id"]
        for item in first_items
    }

    assert (
        second_items[0]["transaction_id"]
        not in first_ids
    )

    # The first user's history must remain unchanged.
    final_response = get_history(environment)

    assert final_response.status_code == 200

    assert (
        final_response.json()["items"]
        == first_items
    )