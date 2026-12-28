"""
PostgreSQL Integration Tests

Runs against an explicitly configured disposable test database (TEST_DB_NAME)
and an isolated per-test PostgreSQL schema when RUN_POSTGRES_TESTS=1.
Fails closed if the target database matches the normal project database or lacks
an explicit test identifier, preventing accidental drops on real data.
"""

import os
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import app.main as main_module
from app.db.database import Base
from app.main import app
from app.models import Asset, Holding, Transaction, User, Wallet

DISALLOWED_DB_NAMES = frozenset(
    {
        "",
        "trading_simulator",
        "postgres",
        "template0",
        "template1",
    }
)


def resolve_disposable_test_db_url() -> tuple[URL, str, str]:
    """
    Validate and build a PostgreSQL connection URL strictly for a disposable
    test database. Raises RuntimeError (fail closed) if misconfigured.
    """

    normal_db = (os.getenv("DB_NAME") or "trading_simulator").strip()
    test_db = (os.getenv("TEST_DB_NAME") or "").strip()

    if not test_db:
        raise RuntimeError(
            "Refusing PostgreSQL integration test: TEST_DB_NAME must be set "
            "to a dedicated disposable test database."
        )

    test_db_lower = test_db.lower()
    if test_db_lower == normal_db.lower():
        raise RuntimeError(
            f"Refusing PostgreSQL integration test: TEST_DB_NAME ({test_db!r}) "
            f"must not match project DB_NAME ({normal_db!r})."
        )

    if test_db_lower in DISALLOWED_DB_NAMES or "test" not in test_db_lower:
        raise RuntimeError(
            f"Refusing PostgreSQL integration test: TEST_DB_NAME ({test_db!r}) "
            "must be a dedicated test database containing 'test'."
        )

    password = (os.getenv("TEST_DB_PASSWORD") or os.getenv("DB_PASSWORD") or "").strip()
    if not password:
        raise RuntimeError(
            "Refusing PostgreSQL integration test: TEST_DB_PASSWORD or "
            "DB_PASSWORD must be configured."
        )

    host = (os.getenv("TEST_DB_HOST") or os.getenv("DB_HOST") or "127.0.0.1").strip()
    port = int((os.getenv("TEST_DB_PORT") or os.getenv("DB_PORT") or "5432").strip())
    user = (os.getenv("TEST_DB_USER") or os.getenv("DB_USER") or "trading_user").strip()

    url = URL.create(
        drivername="postgresql+psycopg",
        username=user,
        password=password,
        host=host,
        port=port,
        database=test_db,
    )
    return url, test_db, normal_db


def verify_connected_database_is_test(connection, expected_test_db: str, normal_db: str) -> None:
    """
    Double-check current_database() on the live server connection before any DDL.
    """

    active_db = str(connection.execute(text("SELECT current_database()")).scalar_one())
    if active_db.lower() != expected_test_db.lower() or active_db.lower() == normal_db.lower():
        raise RuntimeError(
            f"Fail-closed DB guard triggered: connected to {active_db!r}, "
            f"expected disposable test DB {expected_test_db!r}."
        )


def test_fail_closed_requires_test_db_name(monkeypatch):
    """
    Verify integration tests fail closed when TEST_DB_NAME is unset.
    """

    monkeypatch.delenv("TEST_DB_NAME", raising=False)
    monkeypatch.setenv("DB_PASSWORD", "dummy")

    with pytest.raises(RuntimeError, match="TEST_DB_NAME must be set"):
        resolve_disposable_test_db_url()


@pytest.mark.parametrize(
    "bad_db_name",
    ["trading_simulator", "postgres", "template1", "staging_db", "TRADING_SIMULATOR"],
)
def test_fail_closed_rejects_non_test_databases(monkeypatch, bad_db_name):
    """
    Verify integration tests refuse to target normal or system databases.
    """

    monkeypatch.setenv("DB_NAME", "trading_simulator")
    monkeypatch.setenv("TEST_DB_NAME", bad_db_name)
    monkeypatch.setenv("TEST_DB_PASSWORD", "dummy")

    with pytest.raises(RuntimeError, match="Refusing PostgreSQL integration test"):
        resolve_disposable_test_db_url()


def test_disposable_test_db_url_accepted(monkeypatch):
    """
    Verify an isolated disposable test DB name builds a valid URL.
    """

    monkeypatch.setenv("DB_NAME", "trading_simulator")
    monkeypatch.setenv("TEST_DB_NAME", "trading_simulator_test")
    monkeypatch.setenv("TEST_DB_PASSWORD", "ci_only_pass")

    url, test_db, normal_db = resolve_disposable_test_db_url()
    assert test_db == "trading_simulator_test"
    assert normal_db == "trading_simulator"
    assert url.database == "trading_simulator_test"


@pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_TESTS") != "1",
    reason="Set RUN_POSTGRES_TESTS=1 with TEST_DB_NAME pointing to a disposable test DB",
)
def test_postgres_health_endpoint(monkeypatch):
    """
    Verify /health/database returns HTTP 200 against the disposable test PostgreSQL DB.
    """

    url, test_db, normal_db = resolve_disposable_test_db_url()
    test_engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})

    try:
        with test_engine.connect() as conn:
            verify_connected_database_is_test(conn, test_db, normal_db)

        monkeypatch.setattr(main_module, "get_engine", lambda: test_engine)
        with TestClient(app) as client:
            response = client.get("/health/database")

        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
    finally:
        test_engine.dispose()


@pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_TESTS") != "1",
    reason="Set RUN_POSTGRES_TESTS=1 with TEST_DB_NAME pointing to a disposable test DB",
)
def test_postgres_ledger_schema_and_constraints():
    """
    Verify all ledger tables (User, Wallet, Asset, Holding, Transaction) and
    financial constraints on PostgreSQL inside an isolated disposable schema.
    Never creates or drops tables in the normal project database.
    """

    url, test_db, normal_db = resolve_disposable_test_db_url()
    schema_name = f"ci_ledger_{uuid4().hex[:12]}"
    admin_engine = create_engine(url, isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 5})
    schema_engine = None

    try:
        with admin_engine.connect() as conn:
            verify_connected_database_is_test(conn, test_db, normal_db)
            conn.execute(text(f'CREATE SCHEMA "{schema_name}"'))

        schema_engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})

        @event.listens_for(schema_engine, "connect")
        def set_isolated_schema(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute(f'SET search_path TO "{schema_name}"')
            cursor.close()

        ledger_tables = [
            User.__table__,
            Wallet.__table__,
            Asset.__table__,
            Holding.__table__,
            Transaction.__table__,
        ]
        Base.metadata.create_all(schema_engine, tables=ledger_tables)

        with Session(schema_engine) as session:
            user = User(
                full_name="CI Postgres User",
                email="pg-ci@example.com",
                password_hash="test_only_hash",
            )
            session.add(user)
            session.flush()

            wallet = Wallet(
                user_id=user.id,
                balance=Decimal("10000.00000000"),
            )
            asset = Asset(
                symbol="AAPL",
                name="Apple Inc.",
                asset_type="STOCK",
                exchange="NASDAQ",
            )
            session.add_all([wallet, asset])
            session.flush()

            holding = Holding(
                wallet_id=wallet.id,
                asset_id=asset.id,
                quantity=Decimal("2.50000000"),
                cost_basis=Decimal("500.00000000"),
            )
            initial_credit = Transaction(
                wallet_id=wallet.id,
                transaction_type="INITIAL_CREDIT",
                total_amount=Decimal("10000.00000000"),
            )
            buy_tx = Transaction(
                wallet_id=wallet.id,
                asset_id=asset.id,
                transaction_type="BUY",
                quantity=Decimal("2.50000000"),
                unit_price=Decimal("200.00000000"),
                total_amount=Decimal("500.00000000"),
            )
            session.add_all([holding, initial_credit, buy_tx])
            session.commit()

            # Verify negative wallet balance check constraint on PostgreSQL
            bad_wallet = Wallet(user_id=user.id, balance=Decimal("-1.00"))
            session.add(bad_wallet)
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()

            # Verify partial unique index rejecting duplicate INITIAL_CREDIT
            dup_credit = Transaction(
                wallet_id=wallet.id,
                transaction_type="INITIAL_CREDIT",
                total_amount=Decimal("1000.00000000"),
            )
            session.add(dup_credit)
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()
    finally:
        if schema_engine is not None:
            schema_engine.dispose()
        with admin_engine.connect() as conn:
            verify_connected_database_is_test(conn, test_db, normal_db)
            conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema_name}" CASCADE'))
        admin_engine.dispose()
