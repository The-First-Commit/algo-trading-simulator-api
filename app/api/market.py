"""
Market Explorer API

Provides searchable stock and cryptocurrency
catalog information to authenticated users.
"""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from fastapi import Response

from app.schemas.market import MarketQuoteResponse

from app.services.price_cache import (
    PriceCache,
    get_price_cache,
)

from app.services.pricing import PricingError
from app.api.auth import get_current_user
from app.db.database import get_db
from app.models import Asset
from app.schemas.market import MarketAssetResponse


router = APIRouter(
    prefix="/market",
    tags=["Market Explorer"],
    dependencies=[Depends(get_current_user)],
)


@router.get(
    "/assets",
    response_model=list[MarketAssetResponse],
)
def get_market_assets(
    db: Annotated[Session, Depends(get_db)],
    asset_type: Literal["STOCK", "CRYPTO"] | None = None,
    search: Annotated[
        str | None,
        Query(max_length=150),
    ] = None,
    limit: Annotated[
        int,
        Query(ge=1, le=100),
    ] = 50,
    offset: Annotated[
        int,
        Query(ge=0),
    ] = 0,
):
    """
    Retrieve active assets with search, category
    filtering and pagination.
    """

    try:

        # Only expose active assets
        statement = select(Asset).where(
            Asset.is_active.is_(True)
        )

        # Filter stocks or cryptocurrencies
        if asset_type is not None:
            statement = statement.where(
                Asset.asset_type == asset_type
            )

        # Case-insensitive symbol and name search
        if search and search.strip():

            term = search.strip()

            statement = statement.where(
                or_(
                    Asset.symbol.icontains(
                        term,
                        autoescape=True,
                    ),
                    Asset.name.icontains(
                        term,
                        autoescape=True,
                    ),
                )
            )

        # Stable ordering and bounded pagination
        statement = (
            statement
            .order_by(Asset.symbol, Asset.id)
            .offset(offset)
            .limit(limit)
        )

        return db.scalars(statement).all()

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Market catalog currently unavailable.",
        ) from None


@router.get(
    "/assets/{asset_id}",
    response_model=MarketAssetResponse,
)
def get_market_asset(
    asset_id: UUID,
    db: Annotated[Session, Depends(get_db)],
):
    """Retrieve a single active market asset."""

    try:

        asset = db.scalar(
            select(Asset).where(
                Asset.id == asset_id,
                Asset.is_active.is_(True),
            )
        )

        if asset is None:
            raise HTTPException(
                status_code=404,
                detail="Market asset not found.",
            )

        return asset

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Market catalog currently unavailable.",
        ) from None
def get_quote_asset(
    asset_id: UUID,
    db: Annotated[Session, Depends(get_db)],
) -> MarketAssetResponse:
    """Read asset details before requesting external prices."""

    try:

        asset = get_market_asset(asset_id, db)

        # Copy loaded fields before releasing the database session
        return MarketAssetResponse.model_validate(asset)

    finally:

        # Release the read-only connection before network I/O
        db.close()


@router.get(
    "/assets/{asset_id}/quote",
    response_model=MarketQuoteResponse,
)
async def get_market_quote(
    response: Response,
    asset: Annotated[
        MarketAssetResponse,
        Depends(get_quote_asset),
    ],
    cache: Annotated[
        PriceCache,
        Depends(get_price_cache),
    ],
):
    """
    Retrieve a validated market quote.

    Uses the cache to reduce external requests.
    Preserves market timestamps and cache status.
    """

    try:

        result = await cache.get_quote(
            asset.symbol,
            asset.asset_type,
        )

        quote = result.quote

        response.headers["Cache-Control"] = "no-store"

        return MarketQuoteResponse(
            asset_id=asset.id,
            symbol=quote.symbol,
            asset_type=quote.asset_type,
            price=quote.price,
            currency=quote.currency,
            provider=quote.provider,
            data_type=quote.data_type,
            market_date=quote.market_date,
            market_timestamp=quote.market_timestamp,
            fetched_at=quote.fetched_at,
            cache_status=result.cache_status,
        )

    except PricingError:

        raise HTTPException(
            status_code=503,
            detail="Market price temporarily unavailable.",
        ) from None