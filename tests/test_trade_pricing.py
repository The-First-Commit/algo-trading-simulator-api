"""
Trade Price Validation Tests
"""

from dataclasses import replace
from datetime import datetime, date, timedelta, timezone
from decimal import Decimal

import pytest

from app.services.price_cache import CachedQuote
from app.services.pricing import PriceQuote

from app.services.trade_pricing import (
    TradePriceError,
    PriceChangedError,
    validate_execution_quote,
)


NOW = datetime(
    2027, 1, 1, 12, 0,
    tzinfo=timezone.utc,
)


def make_stock_quote(**overrides):

    quote = PriceQuote(
        symbol="AAPL",
        asset_type="STOCK",
        price=Decimal("339.98"),
        currency="USD",
        provider="Alpha Vantage",
        data_type="END_OF_DAY",
        market_date=date(2026, 12, 30),
        market_timestamp=None,
        fetched_at=NOW,
    )

    return replace(quote, **overrides)


def verify_stock(quote, status="PROVIDER", **overrides):

    parameters = {
        "symbol": "AAPL",
        "asset_type": "STOCK",
        "expected_unit_price": Decimal("339.98"),
        "expected_market_date": date(2026, 12, 30),
        "now": NOW,
    }

    parameters.update(overrides)

    return validate_execution_quote(
        CachedQuote(
            quote=quote,
            cache_status=status,
        ),
        **parameters,
    )


@pytest.mark.parametrize(
    "status",
    ["PROVIDER", "CACHED"],
)
def test_valid_stock_quote(status):

    result = verify_stock(
        make_stock_quote(),
        status=status,
    )

    assert result == Decimal("339.98000000")


def test_stale_quote_rejected():

    with pytest.raises(TradePriceError):
        verify_stock(
            make_stock_quote(),
            status="STALE",
        )


@pytest.mark.parametrize(
    "overrides",
    [
        {"symbol": "MSFT"},
        {"asset_type": "CRYPTO"},
        {"currency": "EUR"},
        {"data_type": "EXCHANGE_RATE"},
        {"market_date": date(2026, 12, 20)},
        {"market_date": date(2027, 1, 2)},
        {"price": Decimal("0")},
        {"price": Decimal("-1")},
        {"price": Decimal("NaN")},
        {"price": Decimal("Infinity")},
        {"price": Decimal("339.981234567")},
        {"price": Decimal("10000000000000000")},
        {"fetched_at": NOW + timedelta(minutes=1)},
        {"fetched_at": NOW.replace(tzinfo=None)},
    ],
)
def test_invalid_stock_quote(overrides):

    with pytest.raises(TradePriceError):
        verify_stock(
            make_stock_quote(**overrides)
        )


def test_changed_market_price():

    with pytest.raises(PriceChangedError):
        verify_stock(
            make_stock_quote(
                price=Decimal("340.00")
            )
        )


def test_changed_market_date():

    with pytest.raises(PriceChangedError):
        verify_stock(
            make_stock_quote(),
            expected_market_date=date(2026, 12, 29),
        )


def make_crypto_quote(**overrides):

    quote = PriceQuote(
        symbol="BTC",
        asset_type="CRYPTO",
        price=Decimal("95000.12345678"),
        currency="USD",
        provider="Alpha Vantage",
        data_type="EXCHANGE_RATE",
        market_date=NOW.date(),
        market_timestamp=NOW - timedelta(minutes=5),
        fetched_at=NOW,
    )

    return replace(quote, **overrides)


def verify_crypto(quote):

    return validate_execution_quote(
        CachedQuote(
            quote=quote,
            cache_status="PROVIDER",
        ),
        symbol="BTC",
        asset_type="CRYPTO",
        expected_unit_price=Decimal("95000.12345678"),
        expected_market_date=NOW.date(),
        now=NOW,
    )


def test_valid_crypto_quote():

    result = verify_crypto(
        make_crypto_quote()
    )

    assert result == Decimal("95000.12345678")


@pytest.mark.parametrize(
    "timestamp",
    [
        None,
        NOW - timedelta(minutes=31),
        NOW + timedelta(minutes=1),
        NOW.replace(tzinfo=None),
    ],
)
def test_invalid_crypto_timestamp(timestamp):

    with pytest.raises(TradePriceError):
        verify_crypto(
            make_crypto_quote(
                market_timestamp=timestamp
            )
        )