"""
Smart Price Cache Tests

Verify cache hits, expiration, fallback,
request limits and concurrent requests.
"""

import asyncio

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.services.price_cache import PriceCache
from app.services.pricing import PriceQuote, PricingError


class FakeProvider:
    """External provider simulation for isolated tests."""

    def __init__(self):

        self.calls = 0
        self.fail = False

    async def fetch_quote(self, symbol, asset_type):

        self.calls += 1

        if self.fail:
            raise PricingError("Provider unavailable.")

        await asyncio.sleep(0)

        now = datetime.now(timezone.utc)

        return PriceQuote(
            symbol=symbol,
            asset_type=asset_type,
            price=Decimal("150.12345678"),
            currency="USD",
            provider="Test Provider",
            data_type="TEST",
            market_date=now.date(),
            market_timestamp=now,
            fetched_at=now,
        )


def test_cache_prevents_duplicate_requests():

    async def run():

        provider = FakeProvider()
        cache = PriceCache(provider)

        first = await cache.get_quote("AAPL", "STOCK")
        second = await cache.get_quote("aapl", "STOCK")

        assert provider.calls == 1
        assert first.cache_status == "PROVIDER"
        assert second.cache_status == "CACHED"
        assert first.quote == second.quote

    asyncio.run(run())


def test_cache_expiration():

    async def run():

        clock = [0]

        provider = FakeProvider()

        cache = PriceCache(
            provider,
            stock_ttl=10,
            clock=lambda: clock[0],
        )

        await cache.get_quote("AAPL", "STOCK")

        clock[0] = 11

        result = await cache.get_quote("AAPL", "STOCK")

        assert provider.calls == 2
        assert result.cache_status == "PROVIDER"

    asyncio.run(run())


def test_cached_fallback():

    async def run():

        clock = [0]

        provider = FakeProvider()

        cache = PriceCache(
            provider,
            stock_ttl=10,
            clock=lambda: clock[0],
        )

        original = await cache.get_quote("AAPL", "STOCK")

        clock[0] = 11

        provider.fail = True

        fallback = await cache.get_quote("AAPL", "STOCK")

        assert fallback.cache_status == "STALE"
        assert fallback.quote == original.quote

    asyncio.run(run())


def test_expired_fallback_rejected():

    async def run():

        clock = [0]

        provider = FakeProvider()

        cache = PriceCache(
            provider,
            stock_ttl=10,
            fallback_ttl=20,
            clock=lambda: clock[0],
        )

        await cache.get_quote("AAPL", "STOCK")

        clock[0] = 21
        provider.fail = True

        with pytest.raises(PricingError):
            await cache.get_quote("AAPL", "STOCK")

    asyncio.run(run())


def test_request_budget_protection():

    async def run():

        provider = FakeProvider()

        cache = PriceCache(
            provider,
            request_budget=1,
        )

        await cache.get_quote("AAPL", "STOCK")

        with pytest.raises(PricingError):
            await cache.get_quote("BTC", "CRYPTO")

        assert provider.calls == 1

    asyncio.run(run())


def test_concurrent_requests_share_cache():

    async def run():

        provider = FakeProvider()
        cache = PriceCache(provider)

        results = await asyncio.gather(
            *[
                cache.get_quote("BTC", "CRYPTO")
                for _ in range(10)
            ]
        )

        assert provider.calls == 1
        assert len(results) == 10

        assert all(
            result.quote.price == Decimal("150.12345678")
            for result in results
        )

    asyncio.run(run())


def test_provider_failure_cooldown():

    async def run():

        provider = FakeProvider()
        provider.fail = True

        cache = PriceCache(provider)

        for _ in range(3):

            with pytest.raises(PricingError):
                await cache.get_quote("AAPL", "STOCK")

        # Only one external attempt during cooldown
        assert provider.calls == 1

    asyncio.run(run())