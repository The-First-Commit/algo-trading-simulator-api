"""
Authenticated Portfolio Valuation API

Combines wallet holdings with validated market
reference prices to calculate unrealized performance.
"""

import asyncio

from datetime import datetime, timezone
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
)

from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.api.portfolio import get_portfolio_summary

from app.db.database import get_db
from app.models import User

from app.schemas.portfolio import (
    PortfolioHoldingResponse,
    PortfolioSummaryResponse,
)

from app.schemas.valuation import (
    HoldingValuationResponse,
    PortfolioValuationResponse,
)

from app.services.price_cache import (
    PriceCache,
    get_price_cache,
)

from app.services.pricing import PricingError

from app.services.trade_pricing import (
    TradePriceError,
    validate_execution_quote,
)

from app.services.valuation import (
    HoldingValuationInput,
    calculate_holding_valuation,
    calculate_portfolio_valuation,
    ValuationError,
)


router = APIRouter(
    prefix="/portfolio",
    tags=["Portfolio Analytics"],
)


def get_valuation_snapshot(
    response: Response,

    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],

    db: Annotated[
        Session,
        Depends(get_db),
    ],
) -> PortfolioSummaryResponse:
    """
    Retrieve portfolio information before external
    market price requests are performed.
    """

    try:

        return get_portfolio_summary(
            response=response,
            current_user=current_user,
            db=db,
        )

    finally:

        db.close()


async def value_holding(
    holding: PortfolioHoldingResponse,
    cache: PriceCache,
) -> HoldingValuationResponse:
    """
    Value an individual holding using a validated quote.
    """

    common = {
        "asset_id": holding.asset_id,
        "symbol": holding.symbol,
        "name": holding.name,
        "asset_type": holding.asset_type,
        "quantity": holding.quantity,
        "cost_basis": holding.cost_basis,
    }

    try:

        cached_quote = await asyncio.wait_for(
            cache.get_quote(
                holding.symbol,
                holding.asset_type,
            ),
            timeout=8,
        )

        quote = cached_quote.quote

        # Reject stale, invalid or unsupported prices.
        price = validate_execution_quote(
            cached_quote,
            symbol=holding.symbol,
            asset_type=holding.asset_type,
            expected_unit_price=quote.price,
            expected_market_date=quote.market_date,
        )

        valuation = calculate_holding_valuation(
            quantity=holding.quantity,
            cost_basis=holding.cost_basis,
            market_price=price,
        )

        return HoldingValuationResponse(
            **common,

            market_price=price,

            market_value=valuation.market_value,

            unrealized_pnl=valuation.unrealized_pnl,

            return_percentage=valuation.return_percentage,

            price_status="AVAILABLE",

            price_provider=quote.provider,

            market_date=quote.market_date,

            data_type=quote.data_type,

            cache_status=cached_quote.cache_status,
        )

    except (
        PricingError,
        TradePriceError,
        TimeoutError,
    ):

        # Missing prices must not be interpreted as zero.
        return HoldingValuationResponse(
            **common,
            price_status="UNAVAILABLE",
        )


@router.get(
    "/valuation",
    response_model=PortfolioValuationResponse,
)
async def get_portfolio_valuation(
    response: Response,

    snapshot: Annotated[
        PortfolioSummaryResponse,
        Depends(get_valuation_snapshot),
    ],

    cache: Annotated[
        PriceCache,
        Depends(get_price_cache),
    ],
):
    """
    Calculate the authenticated user's portfolio value.

    Full portfolio totals are provided only when all
    active holdings have valid market reference prices.
    """

    try:

        # Obtain holding valuations concurrently.
        # The existing price cache protects provider limits.
        holdings = await asyncio.gather(
            *[
                value_holding(holding, cache)
                for holding in snapshot.holdings
            ]
        )

        valuation_inputs = [
            HoldingValuationInput(
                quantity=holding.quantity,
                cost_basis=holding.cost_basis,
                market_price=holding.market_price,
            )
            for holding in holdings
        ]

        valuation = calculate_portfolio_valuation(
            cash_balance=snapshot.cash_balance,
            holdings=valuation_inputs,
        )

        if valuation.unpriced_holdings == 0:

            valuation_status = "COMPLETE"

        elif valuation.priced_holdings > 0:

            valuation_status = "PARTIAL"

        else:

            valuation_status = "UNAVAILABLE"

        response.headers["Cache-Control"] = "no-store"

        return PortfolioValuationResponse(
            wallet_id=snapshot.wallet_id,

            currency="USD",

            cash_balance=valuation.cash_balance,

            invested_cost=valuation.invested_cost,

            priced_holdings=valuation.priced_holdings,

            unpriced_holdings=valuation.unpriced_holdings,

            priced_market_value=(
                valuation.priced_market_value
            ),

            market_value=valuation.market_value,

            total_portfolio_value=(
                valuation.total_portfolio_value
            ),

            unrealized_pnl=valuation.unrealized_pnl,

            unrealized_return_percentage=(
                valuation.unrealized_return_percentage
            ),

            valuation_status=valuation_status,

            calculated_at=datetime.now(timezone.utc),

            holdings=holdings,
        )

    except ValuationError:

        raise HTTPException(
            status_code=503,
            detail="Portfolio valuation currently unavailable.",
        ) from None