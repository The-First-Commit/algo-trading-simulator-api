"""
Smart Market Price Cache

Reduces external API requests, prevents duplicate
concurrent fetches and supports bounded fallback data.
"""

import asyncio

from collections import deque
from dataclasses import dataclass
from functools import lru_cache
from time import monotonic
from typing import Callable, Literal

from app.services.pricing import (
    PriceQuote,
    PricingError,
    PricingService,
)


@dataclass(frozen=True)
class CachedQuote:
    """Quote with explicit cache status."""

    quote: PriceQuote
    cache_status: Literal["PROVIDER", "CACHED", "STALE"]


@dataclass(frozen=True)
class CacheEntry:
    """Internal cache entry."""

    quote: PriceQuote
    stored_at: float


class PriceCache:
    """Process-local asynchronous quote cache."""

    def __init__(
        self,
        provider: PricingService,
        stock_ttl: int = 14400,
        crypto_ttl: int = 900,
        fallback_ttl: int = 604800,
        request_budget: int = 25,
        retry_cooldown: int = 60,
        clock: Callable[[], float] = monotonic,
    ):

        self.provider = provider

        self.stock_ttl = stock_ttl
        self.crypto_ttl = crypto_ttl
        self.fallback_ttl = fallback_ttl

        self.request_budget = request_budget
        self.retry_cooldown = retry_cooldown

        self.clock = clock

        self._entries: dict[
            tuple[str, str], CacheEntry
        ] = {}

        self._failures: dict[
            tuple[str, str], float
        ] = {}

        self._requests = deque()

        # Serialize provider fetches to protect the budget
        self._lock = asyncio.Lock()

    def _fallback(
        self,
        entry: CacheEntry | None,
        now: float,
    ) -> CachedQuote:

        if (
            entry is not None
            and now - entry.stored_at <= self.fallback_ttl
        ):
            return CachedQuote(
                quote=entry.quote,
                cache_status="STALE",
            )

        raise PricingError(
            "Market price currently unavailable."
        )

    async def get_quote(
        self,
        symbol: str,
        asset_type: Literal["STOCK", "CRYPTO"],
    ) -> CachedQuote:

        symbol = symbol.strip().upper()

        if not symbol or asset_type not in (
            "STOCK",
            "CRYPTO",
        ):
            raise PricingError("Invalid asset request.")

        key = (symbol, asset_type)

        ttl = (
            self.stock_ttl
            if asset_type == "STOCK"
            else self.crypto_ttl
        )

        async with self._lock:

            now = self.clock()

            entry = self._entries.get(key)

            # Return a fresh cached response
            if (
                entry is not None
                and now - entry.stored_at < ttl
            ):
                return CachedQuote(
                    quote=entry.quote,
                    cache_status="CACHED",
                )

            # Prevent rapid retry loops after provider errors
            last_failure = self._failures.get(key)

            if (
                last_failure is not None
                and now - last_failure < self.retry_cooldown
            ):
                return self._fallback(entry, now)

            # Maintain a rolling 24-hour request budget
            while (
                self._requests
                and now - self._requests[0] >= 86400
            ):
                self._requests.popleft()

            if len(self._requests) >= self.request_budget:
                return self._fallback(entry, now)

            # Count attempted provider requests
            self._requests.append(now)

            try:

                quote = await self.provider.fetch_quote(
                    symbol,
                    asset_type,
                )

            except PricingError:

                self._failures[key] = self.clock()

                return self._fallback(
                    entry,
                    self.clock(),
                )

            # Preserve provider timestamps and cache separately
            self._entries[key] = CacheEntry(
                quote=quote,
                stored_at=self.clock(),
            )

            self._failures.pop(key, None)

            return CachedQuote(
                quote=quote,
                cache_status="PROVIDER",
            )


@lru_cache
def get_price_cache() -> PriceCache:
    """Reuse one cache within the application process."""

    return PriceCache(
        provider=PricingService(),
    )