"""
JWT Token Security Tests

Verifies token creation, signature validation,
expiration and authentication security.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
import pytest

from app.core.config import Settings
from app.core.tokens import (
    TOKEN_ISSUER,
    TOKEN_AUDIENCE,
    InvalidAccessTokenError,
    create_access_token,
    decode_access_token,
)


@pytest.fixture
def settings():
    """
    Create isolated authentication test settings.

    Never use the real application's secret key.
    """

    return Settings(
        _env_file=None,
        jwt_secret_key="ab" * 32,
        jwt_algorithm="HS256",
        access_token_expire_minutes=30,
    )


def make_payload(user_id, **overrides):
    """
    Generate reusable sample JWT claims.
    """

    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "iat": now,
        "nbf": now,
        "exp": now + timedelta(minutes=30),
        "iss": TOKEN_ISSUER,
        "aud": TOKEN_AUDIENCE,
        "jti": str(uuid4()),
        "token_type": "access",
    }

    payload.update(overrides)

    return payload


def sign_payload(payload, settings):
    """
    Sign a test payload using the isolated test key.
    """

    return jwt.encode(
        payload,
        settings.get_jwt_signing_key(),
        algorithm=settings.jwt_algorithm,
    )


def test_create_and_decode_access_token(settings):
    """
    Verify successful token creation and validation.
    """

    user_id = uuid4()

    token = create_access_token(user_id, settings)

    assert isinstance(token, str)
    assert decode_access_token(token, settings) == user_id


def test_unique_access_tokens(settings):
    """
    Ensure multiple tokens have unique identifiers.
    """

    user_id = uuid4()

    first_token = create_access_token(user_id, settings)
    second_token = create_access_token(user_id, settings)

    assert first_token != second_token


def test_expired_token_rejected(settings):
    """
    Prevent expired tokens from authenticating users.
    """

    now = datetime.now(timezone.utc)

    payload = make_payload(
        uuid4(),
        iat=now - timedelta(minutes=60),
        nbf=now - timedelta(minutes=60),
        exp=now - timedelta(minutes=10),
    )

    token = sign_payload(payload, settings)

    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(token, settings)


def test_future_token_rejected(settings):
    """
    Reject tokens that are not yet valid.
    """

    payload = make_payload(
        uuid4(),
        nbf=datetime.now(timezone.utc)
        + timedelta(minutes=10),
    )

    token = sign_payload(payload, settings)

    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(token, settings)


def test_wrong_signing_key_rejected(settings):
    """
    Reject tokens signed using another secret.
    """

    token = create_access_token(uuid4(), settings)

    different_settings = Settings(
        _env_file=None,
        jwt_secret_key="cd" * 32,
        jwt_algorithm="HS256",
    )

    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(token, different_settings)


def test_tampered_token_rejected(settings):
    """
    Reject tokens with a modified signature.
    """

    token = create_access_token(uuid4(), settings)

    header, payload, signature = token.split(".")

    replacement = "B" if signature[0] == "A" else "A"

    modified_signature = replacement + signature[1:]

    tampered_token = (
        f"{header}.{payload}.{modified_signature}"
    )

    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(tampered_token, settings)


@pytest.mark.parametrize(
    "token",
    [
        "",
        "invalid-token",
        "invalid.jwt.token",
    ],
)
def test_malformed_token_rejected(settings, token):
    """
    Reject incorrectly formatted authentication tokens.
    """

    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(token, settings)


@pytest.mark.parametrize(
    "field,value",
    [
        ("iss", "wrong-issuer"),
        ("aud", "wrong-audience"),
        ("sub", "invalid-user-id"),
        ("jti", "invalid-token-id"),
        ("token_type", "refresh"),
        ("iat", "invalid-timestamp"),
    ],
)
def test_invalid_claims_rejected(settings, field, value):
    """
    Reject tokens containing invalid authentication claims.
    """

    payload = make_payload(
        uuid4(),
        **{field: value},
    )

    token = sign_payload(payload, settings)

    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(token, settings)


def test_missing_expiration_rejected(settings):
    """
    Prevent tokens without an expiration time.
    """

    payload = make_payload(uuid4())

    del payload["exp"]

    token = sign_payload(payload, settings)

    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(token, settings)


def test_unsigned_token_rejected(settings):
    """
    Prevent acceptance of unsigned JWT tokens.
    """

    payload = make_payload(uuid4())

    token = jwt.encode(
        payload,
        key="",
        algorithm="none",
    )

    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(token, settings)