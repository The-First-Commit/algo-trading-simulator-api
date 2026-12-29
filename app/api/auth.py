"""
Authentication API Routes

Exposes secure user registration endpoints.
"""

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.auth import (
    RegisterRequest,
    RegisterResponse,
)
from app.services.auth import (
    DuplicateEmailError,
    register_user,
)


class SafeAuthRoute(APIRoute):
    """
    Prevent submitted passwords from appearing
    in request validation error responses.
    """

    def get_route_handler(self):

        original_handler = super().get_route_handler()

        async def safe_handler(request):

            try:
                return await original_handler(request)

            except RequestValidationError as error:

                # Return validation details without raw inputs
                details = [
                    {
                        "loc": item["loc"],
                        "msg": item["msg"],
                        "type": item["type"],
                    }
                    for item in error.errors()
                ]

                raise HTTPException(
                    status_code=422,
                    detail=details,
                ) from None

        return safe_handler


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
    route_class=SafeAuthRoute,
)


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    data: RegisterRequest,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Create a user account and virtual trading wallet.
    """

    try:
        return register_user(db, data)

    except DuplicateEmailError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered.",
        ) from None

    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Registration currently unavailable.",
        ) from None