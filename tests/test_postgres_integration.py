"""
PostgreSQL Integration Tests

Executed when RUN_POSTGRES_TESTS=1 is set with a reachable PostgreSQL instance
(such as the isolated PostgreSQL service in GitHub Actions or local Compose DB).
"""

import os
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.database import Base, get_engine, get_session_factory
from app.main import app
from app.models import User, Wallet

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_TESTS") != "1",
    reason="Set RUN_POSTGRES_TESTS=1 with a running PostgreSQL service",
)


@pytest.fixture(autouse=True)
def reset_cached_db_state():
    """
    Clear cached settings and engine so CI/local DB env vars take effect.
    """

    get_settings.cache_clear()
    get_session_factory.cache_clear()
    get_engine.cache_clear()
    yield
    if get_engine.cache_info().currsize > 0:
        get_engine().dispose()
    get_session_factory.cache_clear()
    get_engine.cache_clear()
    get_settings.cache_clear()


def test_postgres_health_endpoint():
    """
    Verify /health/database returns HTTP 200 against a live PostgreSQL service.
    """

    with TestClient(app) as client:
        response = client.get("/health/database")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_postgres_ledger_schema_and_constraints():
    """
    Verify User and Wallet tables and check constraints work on PostgreSQL.
    """

    engine = get_engine()
    Base.metadata.drop_all(engine, tables=[Wallet.__table__, User.__table__])
    Base.metadata.create_all(engine, tables=[User.__table__, Wallet.__table__])

    try:
        with Session(engine) as session:
            session.execute(text("SELECT 1"))

            user = User(
                full_name="CI Postgres User",
                email="pg-ci@example.com",
                password_hash="test_only_hash",
            )
            session.add(user)
            session.flush()

            wallet = Wallet(
                user_id=user.id,
                balance=Decimal("1000.25000000"),
            )
            session.add(wallet)
            session.commit()

            assert wallet.balance == Decimal("1000.25000000")

            negative_wallet = Wallet(
                user_id=user.id,
                balance=Decimal("-1.00"),
            )
            session.add(negative_wallet)
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()
    finally:
        Base.metadata.drop_all(engine, tables=[Wallet.__table__, User.__table__])
