"""
Application Configuration Module

Manages centralized application, database,
CORS and JWT authentication settings.
"""

import re

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    """

    # ==========================================
    # APPLICATION CONFIGURATION
    # ==========================================

    app_env: str = "development"

    cors_origins: str = (
        "http://localhost:3000,http://localhost:5173"
    )

    # ==========================================
    # DATABASE CONFIGURATION
    # ==========================================

    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "trading_simulator"
    db_user: str = "trading_user"

    # Protect database password from accidental display
    db_password: SecretStr | None = None

    # ==========================================
    # JWT AUTHENTICATION CONFIGURATION
    # ==========================================

    # Secret key used to sign and verify JWT tokens
    jwt_secret_key: SecretStr | None = None

    # Restrict authentication to the HS256 algorithm
    jwt_algorithm: Literal["HS256"] = "HS256"

    # Access token lifetime in minutes
    access_token_expire_minutes: int = Field(
        default=30,
        ge=1,
        le=60,
    )

    # ==========================================
    # ENVIRONMENT CONFIGURATION
    # ==========================================

    # Market data configuration
    alpha_vantage_api_key: SecretStr | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def get_cors_origins_list(self) -> list[str]:
        """
        Convert comma-separated CORS origins into a list.
        """

        return [
            origin.strip().rstrip("/")
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    def get_jwt_signing_key(self) -> str:
        """
        Return the configured JWT signing key.

        Reject missing or incorrectly formatted keys
        before generating or verifying tokens.
        """

        if self.jwt_secret_key is None:
            raise RuntimeError(
                "JWT_SECRET_KEY is not configured."
            )

        secret = self.jwt_secret_key.get_secret_value()

        # Require a 32-byte key represented as 64 hex characters
        if not re.fullmatch(r"[0-9a-fA-F]{64}", secret):
            raise RuntimeError(
                "JWT_SECRET_KEY must contain 64 hexadecimal characters."
            )

        return secret


@lru_cache
def get_settings() -> Settings:
    """
    Create and cache application settings.
    """

    return Settings()