"""
Secure Paper Trading API

Executes virtual BUY and SELL orders using authenticated
accounts, server-side market quotes and atomic transactions.
"""

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
    status,
)

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from starlette.concurrency import run_in_threadpool

from app.api.auth import get_current_user
from app.db.database import get_db
from app.models import Asset, User

from app.schemas.trade import (
    TradeRequest,
    TradeResponse,
)

from app.services.price_cache import (
    PriceCache,
    get_price_cache,
)

from app.services.pricing import PricingError

from app.services.trade_pricing import (
    TradePriceError,
    PriceChangedError,
)

from app.services.trade_math import (
    TradeCalculationError,
)

from app.services.trade_execution import (
    execute_trade,
    TradeExecutionError,
    DuplicateOrderError,
)


router = APIRouter(
    prefix="/trades",
    tags=["Paper Trading"],
)


@dataclass(frozen=True)
class TradeContext:
    """
    Immutable trading context prepared before network I/O.
    """

    engine: Engine
    user_id: UUID
    symbol: str
    asset_type: str
    request: TradeRequest


def prepare_trade(
    data: TradeRequest,
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
    db: Annotated[
        Session,
        Depends(get_db),
    ],
) -> TradeContext:
    """
    Validate the authenticated account and selected asset.

    Release the read-only database session before obtaining
    an external market quote.
    """

    try:

        user_id = current_user.id

        asset = db.scalar(
            select(Asset).where(
                Asset.id == data.asset_id,
                Asset.is_active.is_(True),
            )
        )

        if asset is None:
            raise HTTPException(
                status_code=404,
                detail="Market asset not found.",
            )

        if asset.asset_type not in ("STOCK", "CRYPTO"):
            raise HTTPException(
                status_code=409,
                detail="Unsupported market asset.",
            )

        engine = db.get_bind()

        if not isinstance(engine, Engine):
            raise HTTPException(
                status_code=503,
                detail="Trading database unavailable.",
            )

        return TradeContext(
            engine=engine,
            user_id=user_id,
            symbol=asset.symbol,
            asset_type=asset.asset_type,
            request=data,
        )

    except SQLAlchemyError:

        raise HTTPException(
            status_code=503,
            detail="Trading database unavailable.",
        ) from None

    finally:

        db.close()


@router.post(
    "",
    response_model=TradeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_trade(
    response: Response,
    context: Annotated[
        TradeContext,
        Depends(prepare_trade),
    ],
    cache: Annotated[
        PriceCache,
        Depends(get_price_cache),
    ],
):
    """
    Execute a virtual market order.

    All prices are obtained from the server-side quote
    service. The submitted expected price is used only
    to confirm that the market quote has not changed.
    """

    data = context.request

    try:

        # Obtain the server-side market quote before
        # opening the atomic trading transaction.
        cached_quote = await cache.get_quote(
            context.symbol,
            context.asset_type,
        )

        # Execute blocking database operations in a worker.
        result = await run_in_threadpool(
            execute_trade,
            context.engine,
            user_id=context.user_id,
            asset_id=data.asset_id,
            client_order_id=data.client_order_id,
            side=data.side,
            quantity=data.quantity,
            expected_unit_price=data.expected_unit_price,
            expected_market_date=data.expected_market_date,
            cached_quote=cached_quote,
        )

        calculation = result.calculation
        quote = cached_quote.quote

        # Prevent caching private trading information.
        response.headers["Cache-Control"] = "no-store"

        return TradeResponse(
            transaction_id=result.transaction_id,
            client_order_id=result.client_order_id,
            asset_id=result.asset_id,
            symbol=result.symbol,
            side=result.side,
            quantity=result.quantity,
            unit_price=result.unit_price,
            total_amount=calculation.total_amount,
            cash_balance=calculation.cash_balance,
            holding_quantity=calculation.holding_quantity,
            holding_cost_basis=(
                calculation.holding_cost_basis
            ),
            currency="USD",
            price_provider=quote.provider,
            market_date=quote.market_date,
            data_type=quote.data_type,
            created_at=result.created_at,
        )

    except DuplicateOrderError:

        raise HTTPException(
            status_code=409,
            detail="This order has already been executed.",
        ) from None

    except PriceChangedError:

        raise HTTPException(
            status_code=409,
            detail=(
                "Market price or date has changed. "
                "Refresh the quote before trading."
            ),
        ) from None

    except TradeCalculationError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from None

    except TradeExecutionError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from None

    except (PricingError, TradePriceError):

        raise HTTPException(
            status_code=503,
            detail=(
                "A valid market price is currently unavailable."
            ),
        ) from None

    except SQLAlchemyError:

        raise HTTPException(
            status_code=503,
            detail="Trading is temporarily unavailable.",
        ) from None