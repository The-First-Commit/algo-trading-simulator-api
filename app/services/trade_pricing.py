"""
Trade Price Validation

Ensures that paper trades use valid,
sufficiently recent server-side market quotes.
"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, localcontext

from app.services.price_cache import CachedQuote


PRICE_SCALE = Decimal("0.00000001")

MAX_PRICE = Decimal(
    "9999999999999999.99999999"
)

MAX_STOCK_AGE_DAYS = 4

MAX_CRYPTO_AGE = timedelta(minutes=30)


class TradePriceError(ValueError):
    """Market quote cannot be used for execution."""


class PriceChangedError(TradePriceError):
    """Market price differs from the confirmed quote."""


def validate_execution_quote(
    cached_quote: CachedQuote,
    *,
    symbol: str,
    asset_type: str,
    expected_unit_price: Decimal,
    expected_market_date: date,
    now: datetime | None = None,
) -> Decimal:
    """
    Validate a server-side market quote before trading.

    Returns a database-compatible Decimal execution price.
    """

    if now is None:
        now = datetime.now(timezone.utc)

    if now.utcoffset() is None:
        raise TradePriceError(
            "Invalid verification timestamp."
        )

    now = now.astimezone(timezone.utc)

    quote = cached_quote.quote

    # Reject expired fallback quotes.
    if cached_quote.cache_status not in (
        "PROVIDER",
        "CACHED",
    ):
        raise TradePriceError(
            "Stale market quotes cannot be used for trading."
        )

    # Ensure that the quote belongs to the requested asset.
    if (
        quote.symbol != symbol.strip().upper()
        or quote.asset_type != asset_type
    ):
        raise TradePriceError(
            "Market quote does not match the requested asset."
        )

    # Wallets currently support USD only.
    if quote.currency != "USD":
        raise TradePriceError(
            "Unsupported quote currency."
        )

    # Reject invalid or future fetch timestamps.
    if (
        quote.fetched_at.utcoffset() is None
        or quote.fetched_at > now
    ):
        raise TradePriceError(
            "Invalid quote fetch timestamp."
        )

    # Validate stock reference prices.
    if asset_type == "STOCK":

        if quote.data_type != "END_OF_DAY":
            raise TradePriceError(
                "Unsupported stock price type."
            )

        age = (now.date() - quote.market_date).days

        if age < 0 or age > MAX_STOCK_AGE_DAYS:
            raise TradePriceError(
                "Stock reference price is too old or invalid."
            )

    # Validate cryptocurrency exchange rates.
    elif asset_type == "CRYPTO":

        if quote.data_type != "EXCHANGE_RATE":
            raise TradePriceError(
                "Unsupported cryptocurrency price type."
            )

        timestamp = quote.market_timestamp

        if (
            timestamp is None
            or timestamp.utcoffset() is None
        ):
            raise TradePriceError(
                "Cryptocurrency timestamp is missing or invalid."
            )

        timestamp = timestamp.astimezone(timezone.utc)

        if (
            timestamp > quote.fetched_at
            or timestamp.date() != quote.market_date
            or now - timestamp > MAX_CRYPTO_AGE
        ):
            raise TradePriceError(
                "Cryptocurrency quote is expired or invalid."
            )

    else:
        raise TradePriceError(
            "Unsupported asset type."
        )

    # Validate financial price range.
    price = quote.price

    if (
        not isinstance(price, Decimal)
        or not price.is_finite()
        or price <= 0
        or price > MAX_PRICE
    ):
        raise TradePriceError(
            "Invalid execution price."
        )

    # Match database precision without silently changing prices.
    with localcontext() as context:

        context.prec = 60

        normalized_price = price.quantize(PRICE_SCALE)

    if normalized_price != price:
        raise TradePriceError(
            "Market price exceeds supported decimal precision."
        )

    # Compare the latest server-side price with the confirmed price.
    if (
        expected_unit_price != normalized_price
        or expected_market_date != quote.market_date
    ):
        raise PriceChangedError(
            "Market price or date has changed. "
            "Refresh the quote before trading."
        )

    return normalized_price