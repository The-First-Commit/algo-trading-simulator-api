"""
JWT Configuration Tests

Verifies authentication settings, secret protection,
algorithm restrictions and token expiration limits.
"""

import pytest

from pydantic import ValidationError

from app.core.config import Settings


@pytest.fixture
def settings_factory(monkeypatch):
    """
    Isolate JWT tests from real environment settings.
    """

    variables = [
        "JWT_SECRET_KEY",
        "JWT_ALGORITHM",
        "ACCESS_TOKEN_EXPIRE_MINUTES",
    ]

    for variable in variables:
        monkeypatch.delenv(variable, raising=False)

    def create_settings(**kwargs):
        return Settings(
            _env_file=None,
            **kwargs,
        )

    return create_settings


def test_jwt_defaults(settings_factory):
    """
    Verify default authentication configuration.
    """

    settings = settings_factory()

    assert settings.jwt_secret_key is None
    assert settings.jwt_algorithm == "HS256"
    assert settings.access_token_expire_minutes == 30


def test_jwt_secret_is_loaded_and_hidden(
    settings_factory,
    monkeypatch,
):
    """
    Verify that the secret is loaded but not displayed.
    """

    # Dummy key used only for automated testing
    test_secret = "ab" * 32

    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        test_secret,
    )

    settings = settings_factory()

    assert settings.get_jwt_signing_key() == test_secret
    assert test_secret not in repr(settings)


@pytest.mark.parametrize(
    "secret",
    [
        None,
        "",
        "replace_with_generated_jwt_secret",
        "z" * 64,
    ],
)
def test_invalid_jwt_secret_rejected(
    settings_factory,
    secret,
):
    """
    Reject missing or incorrectly formatted JWT keys.
    """

    settings = settings_factory(
        jwt_secret_key=secret,
    )

    with pytest.raises(RuntimeError):
        settings.get_jwt_signing_key()


def test_rejects_unsigned_algorithm(settings_factory):
    """
    Prevent unsupported or unsigned JWT algorithms.
    """

    with pytest.raises(ValidationError):
        settings_factory(jwt_algorithm="none")


@pytest.mark.parametrize("minutes", [0, 61])
def test_invalid_token_expiration(
    settings_factory,
    minutes,
):
    """
    Reject invalid token expiration periods.
    """

    with pytest.raises(ValidationError):
        settings_factory(
            access_token_expire_minutes=minutes,
        )