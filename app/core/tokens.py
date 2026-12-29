"""
JWT Token Security Module

Generates and validates signed access tokens
for authenticated trading simulator users.
"""

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import jwt

from app.core.config import Settings, get_settings


# Identify the token issuer and intended application
TOKEN_ISSUER = "algo-trading-simulator"
TOKEN_AUDIENCE = "trading-simulator-api"


class InvalidAccessTokenError(Exception):
    """
    Raised when an access token is invalid or expired.
    """


def create_access_token(
    user_id: UUID,
    settings: Settings | None = None,
) -> str:
    """
    Generate a signed JWT access token for a user.
    """

    if settings is None:
        settings = get_settings()

    # Validate the configured signing key
    secret = settings.get_jwt_signing_key()

    # Use timezone-aware UTC timestamps
    now = datetime.now(timezone.utc)

    expires_at = now + timedelta(
        minutes=settings.access_token_expire_minutes
    )

    # Store authentication claims inside the token
    payload = {
        "sub": str(user_id),
        "iat": now,
        "nbf": now,
        "exp": expires_at,
        "iss": TOKEN_ISSUER,
        "aud": TOKEN_AUDIENCE,
        "jti": str(uuid4()),
        "token_type": "access",
    }

    # Sign the access token using HS256
    return jwt.encode(
        payload,
        secret,
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(
    token: str,
    settings: Settings | None = None,
) -> UUID:
    """
    Validate an access token and return its user ID.

    Reject expired, modified, malformed or
    incorrectly signed tokens.
    """

    if settings is None:
        settings = get_settings()

    # Fail securely if the signing key is missing
    secret = settings.get_jwt_signing_key()

    try:
        # Verify signature, expiration and required claims
        payload = jwt.decode(
            token,
            secret,
            algorithms=[settings.jwt_algorithm],
            issuer=TOKEN_ISSUER,
            audience=TOKEN_AUDIENCE,
            options={
                "require": [
                    "sub",
                    "iat",
                    "nbf",
                    "exp",
                    "iss",
                    "aud",
                    "jti",
                    "token_type",
                ],
            },
        )

        # Accept only access tokens
        if payload["token_type"] != "access":
            raise ValueError("Invalid token type.")

        # Require integer timestamps
        for claim in ("iat", "nbf", "exp"):
            if type(payload[claim]) is not int:
                raise ValueError("Invalid token timestamp.")

        # Verify timestamp consistency
        if not (
            payload["iat"]
            <= payload["nbf"]
            < payload["exp"]
        ):
            raise ValueError("Invalid token lifetime.")

        # Verify the unique token identifier
        UUID(payload["jti"])

        # Return the authenticated user's identifier
        return UUID(payload["sub"])

    except (
        jwt.InvalidTokenError,
        ValueError,
        TypeError,
        AttributeError,
        OverflowError,
    ):
        # Avoid exposing internal security details
        raise InvalidAccessTokenError(
            "Invalid or expired access token."
        ) from None