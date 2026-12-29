"""
Authentication API Routes

Exposes secure user registration endpoints.
"""
from fastapi import Response
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials,
)

from app.core.config import Settings, get_settings
from app.core.tokens import (
    decode_access_token,
    InvalidAccessTokenError,
)
from app.models import User
from app.schemas.auth import UserResponse
from app.schemas.login import LoginRequest, TokenResponse
from app.services.login import (
    authenticate_user,
    InvalidCredentialsError,
)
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
    # Configure Bearer token authentication
bearer_scheme = HTTPBearer(auto_error=False)


@router.post(
    "/login",
    response_model=TokenResponse,
)
def login(
    data: LoginRequest,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    """
    Authenticate a registered user and issue a JWT.
    """

    try:
        result = authenticate_user(
            db,
            data,
            settings,
        )

        # Prevent caching of access tokens
        response.headers["Cache-Control"] = "no-store"

        return result

    except InvalidCredentialsError:

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None

    except (SQLAlchemyError, RuntimeError):

        raise HTTPException(
            status_code=503,
            detail="Authentication currently unavailable.",
        ) from None


def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    """
    Identify the authenticated user from a JWT.
    """

    authentication_error = HTTPException(
        status_code=401,
        detail="Invalid or expired access token.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    # Reject missing or invalid authorization schemes
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
    ):
        raise authentication_error

    try:
        user_id = decode_access_token(
            credentials.credentials,
            settings,
        )

        # Confirm the account still exists
        user = db.get(User, user_id)

        # Reject missing or inactive accounts
        if user is None or not user.is_active:
            raise authentication_error

        return user

    except InvalidAccessTokenError:
        raise authentication_error from None

    except (SQLAlchemyError, RuntimeError):

        raise HTTPException(
            status_code=503,
            detail="Authentication currently unavailable.",
        ) from None


@router.get(
    "/me",
    response_model=UserResponse,
)
def get_profile(
    response: Response,
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
):
    """
    Return the authenticated user's public profile.
    """

    response.headers["Cache-Control"] = "no-store"

    return current_user