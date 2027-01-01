"""
Authenticated Transaction History API

Returns immutable financial ledger records belonging
only to the authenticated user's wallet.
"""

from datetime import timezone
from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
)

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db.database import get_db

from app.models import (
    Asset,
    Transaction,
    User,
    Wallet,
)

from app.schemas.transaction import (
    TransactionResponse,
    TransactionHistoryResponse,
)


router = APIRouter(
    prefix="/transactions",
    tags=["Transaction History"],
)


@router.get(
    "",
    response_model=TransactionHistoryResponse,
)
def get_transaction_history(
    response: Response,

    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],

    db: Annotated[
        Session,
        Depends(get_db),
    ],

    transaction_type: Literal[
        "INITIAL_CREDIT",
        "BUY",
        "SELL",
    ] | None = None,

    limit: Annotated[
        int,
        Query(ge=1, le=100),
    ] = 20,

    offset: Annotated[
        int,
        Query(ge=0),
    ] = 0,
):
    """
    Retrieve the authenticated user's transaction history.

    Supports transaction type filtering and pagination.
    """

    try:

        # Restrict all ledger records to the authenticated user.
        statement = (
            select(Transaction, Asset)
            .select_from(Transaction)
            .join(
                Wallet,
                Wallet.id == Transaction.wallet_id,
            )
            .outerjoin(
                Asset,
                Asset.id == Transaction.asset_id,
            )
            .where(
                Wallet.user_id == current_user.id
            )
        )

        # Apply the optional transaction type filter.
        if transaction_type is not None:

            statement = statement.where(
                Transaction.transaction_type
                == transaction_type
            )

        # Use deterministic ordering and bounded pagination.
        # Request one extra row to determine whether more exist.
        statement = (
            statement
            .order_by(
                Transaction.created_at.desc(),
                Transaction.id.desc(),
            )
            .offset(offset)
            .limit(limit + 1)
        )

        rows = db.execute(statement).all()

        has_more = len(rows) > limit

        items = []

        for transaction, asset in rows[:limit]:

            created_at = transaction.created_at

            # Normalize timestamps to UTC.
            if created_at.tzinfo is None:

                created_at = created_at.replace(
                    tzinfo=timezone.utc
                )

            else:

                created_at = created_at.astimezone(
                    timezone.utc
                )

            items.append(
                TransactionResponse(
                    transaction_id=transaction.id,

                    transaction_type=(
                        transaction.transaction_type
                    ),

                    asset_id=transaction.asset_id,

                    symbol=(
                        asset.symbol if asset else None
                    ),

                    asset_name=(
                        asset.name if asset else None
                    ),

                    asset_type=(
                        asset.asset_type if asset else None
                    ),

                    quantity=transaction.quantity,

                    unit_price=transaction.unit_price,

                    total_amount=transaction.total_amount,

                    cash_delta=transaction.cash_delta,

                    currency="USD",

                    created_at=created_at,
                )
            )

        # Prevent caching private financial records.
        response.headers["Cache-Control"] = "no-store"

        return TransactionHistoryResponse(
            items=items,
            limit=limit,
            offset=offset,
            has_more=has_more,
        )

    except SQLAlchemyError:

        raise HTTPException(
            status_code=503,
            detail="Transaction history currently unavailable.",
        ) from None