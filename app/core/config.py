"""
Application Configuration Module

This module manages environment variables and
centralized application configuration.
"""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    """

    # Application runtime and CORS configuration
    app_env: str = "development"
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    # Database connection configuration
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "trading_simulator"
    db_user: str = "trading_user"

    # Protect password from accidental display
    db_password: SecretStr | None = None

    # Load configuration from the .env file
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def get_cors_origins_list(self) -> list[str]:
        """
        Parse comma-separated CORS_ORIGINS into a normalized origin list.
        """

        return [
            origin.strip().rstrip("/")
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    """
    Create and cache application settings.

    Caching avoids loading the configuration repeatedly.
    """

    return Settings()