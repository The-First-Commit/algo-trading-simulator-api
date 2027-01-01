"""
Asynchronous market pricing service.
"""

from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Literal

import httpx

from app.core.config import get_settings


PROVIDER_URL = "https://www.alphavantage.co/query"


class PricingError(RuntimeError):
    """Market pricing service error."""


@dataclass(frozen=True)
class PriceQuote:
    """Validated market quote."""

    symbol: str
    asset_type: str
    price: Decimal
    currency: str
    provider: str
    data_type: str
    market_date: date
    market_timestamp: datetime | None
    fetched_at: datetime


def validate_price(value) -> Decimal:
    """Reject invalid financial prices."""

    try:
        price = Decimal(str(value))

    except (InvalidOperation, ValueError):
        raise PricingError("Invalid market price.") from None

    if not price.is_finite() or price <= 0:
        raise PricingError("Invalid market price.")

    return price


class PricingService:
    """Asynchronous Alpha Vantage pricing provider."""

    def __init__(self, api_key: str | None = None):

        if api_key is None:
            settings = get_settings()

            if settings.alpha_vantage_api_key:
                api_key = (
                    settings.alpha_vantage_api_key
                    .get_secret_value()
                )

        self._api_key = (api_key or "").strip()

    async def fetch_quote(
        self,
        symbol: str,
        asset_type: Literal["STOCK", "CRYPTO"],
        client: httpx.AsyncClient | None = None,
    ) -> PriceQuote:

        if not self._api_key:
            raise PricingError(
                "Market data API key is not configured."
            )

        symbol = symbol.strip().upper()

        if not symbol:
            raise PricingError("Asset symbol is required.")

        if asset_type == "STOCK":

            params = {
                "function": "GLOBAL_QUOTE",
                "symbol": symbol,
                "apikey": self._api_key,
            }

        elif asset_type == "CRYPTO":

            params = {
                "function": "CURRENCY_EXCHANGE_RATE",
                "from_currency": symbol,
                "to_currency": "USD",
                "apikey": self._api_key,
            }

        else:
            raise PricingError("Unsupported asset type.")

        try:

            if client is not None:

                response = await client.get(
                    PROVIDER_URL,
                    params=params,
                    timeout=10.0,
                )

            else:

                async with httpx.AsyncClient(
                    timeout=10.0
                ) as http_client:

                    response = await http_client.get(
                        PROVIDER_URL,
                        params=params,
                    )

            response.raise_for_status()

            payload = response.json()

        except (httpx.HTTPError, ValueError):

            raise PricingError(
                "Market data provider unavailable."
            ) from None

        if not isinstance(payload, dict):

            raise PricingError(
                "Invalid market data response."
            )

        if any(
            key in payload
            for key in (
                "Note",
                "Information",
                "Error Message",
            )
        ):

            raise PricingError(
                "Market provider rejected the request "
                "or its usage limit was reached."
            )

        try:

            fetched_at = datetime.now(timezone.utc)

            if asset_type == "STOCK":

                quote = payload["Global Quote"]

                if quote["01. symbol"].upper() != symbol:
                    raise PricingError(
                        "Unexpected asset symbol."
                    )

                market_date = date.fromisoformat(
                    quote["07. latest trading day"]
                )

                return PriceQuote(
                    symbol=symbol,
                    asset_type="STOCK",
                    price=validate_price(
                        quote["05. price"]
                    ),
                    currency="USD",
                    provider="Alpha Vantage",
                    data_type="END_OF_DAY",
                    market_date=market_date,
                    market_timestamp=None,
                    fetched_at=fetched_at,
                )

            quote = payload[
                "Realtime Currency Exchange Rate"
            ]

            if (
                quote["1. From_Currency Code"].upper()
                != symbol
                or quote["3. To_Currency Code"].upper()
                != "USD"
            ):
                raise PricingError(
                    "Unexpected currency pair."
                )

            if quote["7. Time Zone"] != "UTC":

                raise PricingError(
                    "Unsupported market timestamp timezone."
                )

            market_timestamp = datetime.strptime(
                quote["6. Last Refreshed"],
                "%Y-%m-%d %H:%M:%S",
            ).replace(tzinfo=timezone.utc)

            return PriceQuote(
                symbol=symbol,
                asset_type="CRYPTO",
                price=validate_price(
                    quote["5. Exchange Rate"]
                ),
                currency="USD",
                provider="Alpha Vantage",
                data_type="EXCHANGE_RATE",
                market_date=market_timestamp.date(),
                market_timestamp=market_timestamp,
                fetched_at=fetched_at,
            )

        except (
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
        ):

            raise PricingError(
                "Incomplete or invalid market quote."
            ) from None
