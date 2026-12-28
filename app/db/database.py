"""
Database Connection Module

This module manages the PostgreSQL database engine,
SQLAlchemy sessions and the base database model.
"""

from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    """
    Base class inherited by all SQLAlchemy database models.

    Examples: User, Wallet, Asset, Holding and Transaction.
    """

    pass


@lru_cache
def get_engine():
    """
    Create and reuse the PostgreSQL database engine.
    """

    # Load database configuration
    settings = get_settings()

    # Verify that database credentials are configured
    if (
        settings.db_password is None
        or not settings.db_password.get_secret_value()
    ):
        raise RuntimeError("DB_PASSWORD is not configured")

    # Construct the PostgreSQL connection URL safely
    database_url = URL.create(
        drivername="postgresql+psycopg",
        username=settings.db_user,
        password=settings.db_password.get_secret_value(),
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
    )

    # Create the SQLAlchemy database engine
    return create_engine(
        database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5},
    )


@lru_cache
def get_session_factory():
    """
    Create a reusable factory for database sessions.
    """

    return sessionmaker(
        bind=get_engine(),
        autoflush=False,
        expire_on_commit=False,
    )


def get_db():
    """
    Provide a database session for each API request.

    Close the session automatically after processing.
    """

    # Open a database session
    session = get_session_factory()()

    try:
        # Provide the session to the API endpoint
        yield session

    finally:
        # Release database resources
        session.close()