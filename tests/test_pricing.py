"""
Market Pricing Service Tests

Uses mocked HTTP responses to verify financial
precision, provider errors and timestamps.

No external API calls are made.
"""

import asyncio

from datetime import date, datetime, timezone
from decimal import Decimal

import httpx
import pytest

from app.services.pricing import (
    PricingError,
    PricingService,
    validate_price,
)


def fetch_mock_quote(
    payload,
    symbol="AAPL",
    asset_type="STOCK",
):
    """Simulate an external market API response."""

    async def run():

        def handler(request):

            return httpx.Response(
                status_code=200,
                json=payload,
            )

        transport = httpx.MockTransport(handler)

        async with httpx.AsyncClient(
            transport=transport,
        ) as client:

            service = PricingService(
                api_key="test-only-key"
            )

            return await service.fetch_quote(
                symbol,
                asset_type,
                client=client,
            )

    return asyncio.run(run())


def test_stock_quote():
    """Verify stock prices and trading dates."""

    payload = {
        "Global Quote": {
            "01. symbol": "AAPL",
            "05. price": "192.12340000",
            "07. latest trading day": "2026-12-29",
        }
    }

    quote = fetch_mock_quote(payload)

    assert quote.symbol == "AAPL"

    assert quote.price == Decimal("192.12340000")

    assert quote.currency == "USD"
    assert quote.asset_type == "STOCK"
    assert quote.provider == "Alpha Vantage"
    assert quote.data_type == "END_OF_DAY"

    assert quote.market_date == date(2026, 12, 29)

    # A daily quote must not invent an intraday timestamp
    assert quote.market_timestamp is None


def test_crypto_quote():
    """Verify cryptocurrency pricing and UTC timestamps."""

    payload = {
        "Realtime Currency Exchange Rate": {
            "1. From_Currency Code": "BTC",
            "3. To_Currency Code": "USD",
            "5. Exchange Rate": "95000.12345678",
            "6. Last Refreshed": "2026-12-29 12:30:00",
            "7. Time Zone": "UTC",
        }
    }

    quote = fetch_mock_quote(
        payload,
        symbol="BTC",
        asset_type="CRYPTO",
    )

    assert quote.symbol == "BTC"

    assert quote.price == Decimal("95000.12345678")

    assert quote.asset_type == "CRYPTO"

    assert quote.market_timestamp == datetime(
        2026,
        12,
        29,
        12,
        30,
        tzinfo=timezone.utc,
    )


@pytest.mark.parametrize(
    "value",
    [
        "0",
        "-10",
        "NaN",
        "Infinity",
        "INVALID",
        None,
    ],
)
def test_invalid_prices(value):
    """Reject unusable financial prices."""

    with pytest.raises(PricingError):
        validate_price(value)


@pytest.mark.parametrize(
    "payload",
    [
        {"Note": "Rate limit exceeded"},
        {"Information": "API quota reached"},
        {"Error Message": "Invalid request"},
    ],
)
def test_provider_errors(payload):
    """Detect provider errors returned with HTTP 200."""

    with pytest.raises(PricingError):
        fetch_mock_quote(payload)


def test_incomplete_quote():
    """Reject missing quote fields."""

    payload = {
        "Global Quote": {
            "01. symbol": "AAPL",
        }
    }

    with pytest.raises(PricingError):
        fetch_mock_quote(payload)


def test_network_timeout():
    """Handle connection failures safely."""

    async def run():

        def handler(request):
            raise httpx.ReadTimeout("Test timeout")

        transport = httpx.MockTransport(handler)

        async with httpx.AsyncClient(
            transport=transport,
        ) as client:

            service = PricingService(
                api_key="test-only-key"
            )

            await service.fetch_quote(
                "AAPL",
                "STOCK",
                client=client,
            )

    with pytest.raises(
        PricingError,
        match="provider unavailable",
    ):
        asyncio.run(run())


def test_missing_api_key():
    """Reject missing credentials without an API call."""

    service = PricingService(api_key="")

    with pytest.raises(
        PricingError,
        match="API key is not configured",
    ):
        asyncio.run(
            service.fetch_quote(
                "AAPL",
                "STOCK",
            )
        )