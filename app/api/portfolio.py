"""
Portfolio API

Provides authenticated users with their own
wallet balance and current asset holdings.
"""

from decimal import Decimal, localcontext
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
)

from sqlalchemy import and_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db.database import get_db
from app.models import Asset, Holding, User, Wallet

from app.schemas.portfolio import (
    PortfolioHoldingResponse,
    PortfolioSummaryResponse,
)


router = APIRouter(
    prefix="/portfolio",
    tags=["Portfolio"],
)


@router.get(
    "/summary",
    response_model=PortfolioSummaryResponse,
)
def get_portfolio_summary(
    response: Response,
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
    db: Annotated[Session, Depends(get_db)],
):
    """
    Return the authenticated user's wallet
    and active portfolio holdings.
    """

    try:

        # Retrieve wallet and holdings in a single query.
        # Filter by authenticated user to protect private data.
        statement = (
            select(Wallet, Holding, Asset)
            .select_from(Wallet)
            .outerjoin(
                Holding,
                and_(
                    Holding.wallet_id == Wallet.id,
                    Holding.quantity > 0,
                ),
            )
            .outerjoin(
                Asset,
                Asset.id == Holding.asset_id,
            )
            .where(
                Wallet.user_id == current_user.id
            )
            .order_by(
                Asset.symbol,
                Asset.id,
            )
        )

        rows = db.execute(statement).all()

        # Every registered trader should have a wallet
        if not rows:
            raise HTTPException(
                status_code=404,
                detail="Trading wallet not found.",
            )

        wallet = rows[0][0]

        holdings = []

        # Prepare individual asset information
        for _, holding, asset in rows:

            if holding is None or asset is None:
                continue

            holdings.append(
                PortfolioHoldingResponse(
                    asset_id=asset.id,
                    symbol=asset.symbol,
                    name=asset.name,
                    asset_type=asset.asset_type,
                    exchange=asset.exchange,
                    quantity=holding.quantity,
                    cost_basis=holding.cost_basis,
                )
            )

        # Calculate total invested cost without float rounding
        with localcontext() as context:

            context.prec = 50

            invested_cost = sum(
                (
                    holding.cost_basis
                    for holding in holdings
                ),
                Decimal("0"),
            )

        # Prevent caching of private portfolio information
        response.headers["Cache-Control"] = "no-store"

        return PortfolioSummaryResponse(
            wallet_id=wallet.id,
            currency=wallet.currency,
            cash_balance=wallet.balance,
            invested_cost=invested_cost,
            holdings_count=len(holdings),
            holdings=holdings,
        )

    except SQLAlchemyError:

        # Avoid exposing internal database details
        raise HTTPException(
            status_code=503,
            detail="Portfolio currently unavailable.",
        ) from None