"""
Login Authentication Service

Authenticates registered users and generates
secure JWT access tokens.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import (
    hash_password,
    verify_password,
)
from app.core.tokens import create_access_token
from app.models import User
from app.schemas.login import (
    LoginRequest,
    TokenResponse,
)


# Dummy hash used when an account does not exist.
# This helps reduce login timing differences.
DUMMY_PASSWORD_HASH = hash_password(
    "unused-dummy-password-for-verification"
)


class InvalidCredentialsError(Exception):
    """
    Raised when authentication fails.
    """


def authenticate_user(
    db: Session,
    data: LoginRequest,
    settings: Settings,
) -> TokenResponse:
    """
    Authenticate a registered user.
    """

    # Find the user using the normalized email
    user = db.scalar(
        select(User).where(
            User.email == str(data.email)
        )
    )

    # Always perform password verification
    stored_hash = (
        user.password_hash
        if user is not None
        else DUMMY_PASSWORD_HASH
    )

    password_valid = verify_password(
        data.password.get_secret_value(),
        stored_hash,
    )

    # Reject unknown users, invalid passwords
    # and inactive accounts using the same error.
    if (
        user is None
        or not password_valid
        or not user.is_active
    ):
        raise InvalidCredentialsError(
            "Invalid email or password."
        )

    # Generate a secure access token
    token = create_access_token(
        user.id,
        settings,
    )

    return TokenResponse(
        access_token=token,
        expires_in=(
            settings.access_token_expire_minutes * 60
        ),
    )