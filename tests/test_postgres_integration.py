
"""
PostgreSQL Integration Tests

Runs against an explicitly configured disposable test database (TEST_DB_NAME)
and an isolated per-test PostgreSQL schema when RUN_POSTGRES_TESTS=1.

Fails closed if the target database matches the normal project database
or lacks an explicit test identifier, preventing accidental drops on real data.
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


# Database names that must never be used for integration tests.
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
    Validate and build a PostgreSQL connection URL strictly
    for a disposable test database.

    Raise RuntimeError if the configuration is unsafe.
    """

    normal_db = (
        os.getenv("DB_NAME") or "trading_simulator"
    ).strip()

    test_db = (
        os.getenv("TEST_DB_NAME") or ""
    ).strip()

    # Require an explicitly configured test database.
    if not test_db:
        raise RuntimeError(
            "Refusing PostgreSQL integration test: TEST_DB_NAME must be set "
            "to a dedicated disposable test database."
        )

    test_db_lower = test_db.lower()

    # Prevent tests from accessing the ordinary project database.
    if test_db_lower == normal_db.lower():
        raise RuntimeError(
            f"Refusing PostgreSQL integration test: TEST_DB_NAME ({test_db!r}) "
            f"must not match project DB_NAME ({normal_db!r})."
        )

    # Reject system databases and non-test database names.
    if (
        test_db_lower in DISALLOWED_DB_NAMES
        or "test" not in test_db_lower
    ):
        raise RuntimeError(
            f"Refusing PostgreSQL integration test: TEST_DB_NAME ({test_db!r}) "
            "must be a dedicated test database containing 'test'."
        )

    # Load test database credentials.
    password = (
        os.getenv("TEST_DB_PASSWORD")
        or os.getenv("DB_PASSWORD")
        or ""
    ).strip()

    if not password:
        raise RuntimeError(
            "Refusing PostgreSQL integration test: TEST_DB_PASSWORD or "
            "DB_PASSWORD must be configured."
        )

    # Load PostgreSQL connection settings.
    host = (
        os.getenv("TEST_DB_HOST")
        or os.getenv("DB_HOST")
        or "127.0.0.1"
    ).strip()

    port = int(
        (
            os.getenv("TEST_DB_PORT")
            or os.getenv("DB_PORT")
            or "5432"
        ).strip()
    )

    user = (
        os.getenv("TEST_DB_USER")
        or os.getenv("DB_USER")
        or "trading_user"
    ).strip()

    # Build the connection URL safely.
    url = URL.create(
        drivername="postgresql+psycopg",
        username=user,
        password=password,
        host=host,
        port=port,
        database=test_db,
    )

    return url, test_db, normal_db


def verify_connected_database_is_test(
    connection,
    expected_test_db: str,
    normal_db: str,
) -> None:
    """
    Verify the active PostgreSQL database before executing
    any schema creation or deletion operations.
    """

    active_db = str(
        connection.execute(
            text("SELECT current_database()")
        ).scalar_one()
    )

    if (
        active_db.lower() != expected_test_db.lower()
        or active_db.lower() == normal_db.lower()
    ):
        raise RuntimeError(
            f"Fail-closed DB guard triggered: connected to {active_db!r}, "
            f"expected disposable test DB {expected_test_db!r}."
        )


def test_fail_closed_requires_test_db_name(monkeypatch):
    """
    Verify integration tests fail when TEST_DB_NAME is unset.
    """

    monkeypatch.delenv(
        "TEST_DB_NAME",
        raising=False,
    )

    monkeypatch.setenv(
        "DB_PASSWORD",
        "dummy",
    )

    with pytest.raises(
        RuntimeError,
        match="TEST_DB_NAME must be set",
    ):
        resolve_disposable_test_db_url()


@pytest.mark.parametrize(
    "bad_db_name",
    [
        "trading_simulator",
        "postgres",
        "template1",
        "staging_db",
        "TRADING_SIMULATOR",
    ],
)
def test_fail_closed_rejects_non_test_databases(
    monkeypatch,
    bad_db_name,
):
    """
    Verify integration tests reject normal and system databases.
    """

    monkeypatch.setenv(
        "DB_NAME",
        "trading_simulator",
    )

    monkeypatch.setenv(
        "TEST_DB_NAME",
        bad_db_name,
    )

    monkeypatch.setenv(
        "TEST_DB_PASSWORD",
        "dummy",
    )

    with pytest.raises(
        RuntimeError,
        match="Refusing PostgreSQL integration test",
    ):
        resolve_disposable_test_db_url()


def test_disposable_test_db_url_accepted(monkeypatch):
    """
    Verify a valid disposable test database configuration
    creates a PostgreSQL connection URL successfully.
    """

    monkeypatch.setenv(
        "DB_NAME",
        "trading_simulator",
    )

    monkeypatch.setenv(
        "TEST_DB_NAME",
        "trading_simulator_test",
    )

    monkeypatch.setenv(
        "TEST_DB_PASSWORD",
        "ci_only_pass",
    )

    url, test_db, normal_db = (
        resolve_disposable_test_db_url()
    )

    assert test_db == "trading_simulator_test"

    assert normal_db == "trading_simulator"

    assert url.database == "trading_simulator_test"


@pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_TESTS") != "1",
    reason=(
        "Set RUN_POSTGRES_TESTS=1 with TEST_DB_NAME "
        "pointing to a disposable test DB"
    ),
)
def test_postgres_health_endpoint(monkeypatch):
    """
    Verify the database health endpoint returns HTTP 200
    against a disposable PostgreSQL test database.
    """

    url, test_db, normal_db = (
        resolve_disposable_test_db_url()
    )

    test_engine = create_engine(
        url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5},
    )

    try:
        # Confirm the active database is safe for testing.
        with test_engine.connect() as connection:
            verify_connected_database_is_test(
                connection,
                test_db,
                normal_db,
            )

        # Replace the application's database engine temporarily.
        monkeypatch.setattr(
            main_module,
            "get_engine",
            lambda: test_engine,
        )

        # Execute the database health endpoint.
        with TestClient(app) as client:
            response = client.get("/health/database")

        assert response.status_code == 200

        assert response.json() == {
            "status": "ok"
        }

    finally:
        # Release database connections.
        test_engine.dispose()


@pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_TESTS") != "1",
    reason=(
        "Set RUN_POSTGRES_TESTS=1 with TEST_DB_NAME "
        "pointing to a disposable test DB"
    ),
)
def test_postgres_ledger_schema_and_constraints():
    """
    Verify all financial ledger tables and database constraints
    inside an isolated PostgreSQL test schema.

    Never creates or drops tables in the normal project database.
    """

    url, test_db, normal_db = (
        resolve_disposable_test_db_url()
    )

    # Generate a unique schema name for this test.
    schema_name = f"ci_ledger_{uuid4().hex[:12]}"

    # Create a separate engine for schema management.
    admin_engine = create_engine(
        url,
        isolation_level="AUTOCOMMIT",
        connect_args={"connect_timeout": 5},
    )

    schema_engine = None

    # Track whether this test successfully created the schema.
    schema_created = False

    try:
        with admin_engine.connect() as connection:

            # Verify database identity before creating a schema.
            verify_connected_database_is_test(
                connection,
                test_db,
                normal_db,
            )

            connection.execute(
                text(f'CREATE SCHEMA "{schema_name}"')
            )

            schema_created = True

        # Create an engine for the isolated test schema.
        schema_engine = create_engine(
            url,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 5},
        )

        @event.listens_for(schema_engine, "connect")
        def set_isolated_schema(
            dbapi_connection,
            _connection_record,
        ):
            """
            Restrict database operations to the isolated schema.
            """

            cursor = dbapi_connection.cursor()

            try:
                cursor.execute(
                    f'SET search_path TO "{schema_name}"'
                )

            finally:
                cursor.close()

        # Register the financial domain tables.
        ledger_tables = [
            User.__table__,
            Wallet.__table__,
            Asset.__table__,
            Holding.__table__,
            Transaction.__table__,
        ]

        # Create tables specifically for ORM constraint testing.
        # The separate migration test suite verifies Alembic.
        Base.metadata.create_all(
            schema_engine,
            tables=ledger_tables,
        )

        with Session(schema_engine) as session:

            # Create a sample user.
            user = User(
                full_name="CI Postgres User",
                email="pg-ci@example.com",
                password_hash="test_only_hash",
            )

            session.add(user)

            session.flush()

            # Create the user's virtual wallet.
            wallet = Wallet(
                user_id=user.id,
                balance=Decimal("10000.00000000"),
            )

            # Create a sample financial asset.
            asset = Asset(
                symbol="AAPL",
                name="Apple Inc.",
                asset_type="STOCK",
                exchange="NASDAQ",
            )

            session.add_all(
                [wallet, asset]
            )

            session.flush()

            # Create a sample asset holding.
            holding = Holding(
                wallet_id=wallet.id,
                asset_id=asset.id,
                quantity=Decimal("2.50000000"),
                cost_basis=Decimal("500.00000000"),
            )

            # Record the initial virtual wallet credit.
            initial_credit = Transaction(
                wallet_id=wallet.id,
                transaction_type="INITIAL_CREDIT",
                total_amount=Decimal("10000.00000000"),
            )

            # Record a sample purchase transaction.
            buy_tx = Transaction(
                wallet_id=wallet.id,
                asset_id=asset.id,
                transaction_type="BUY",
                quantity=Decimal("2.50000000"),
                unit_price=Decimal("200.00000000"),
                total_amount=Decimal("500.00000000"),
            )

            # Save the initial test records.
            session.add_all(
                [
                    holding,
                    initial_credit,
                    buy_tx,
                ]
            )

            session.commit()

            # --------------------------------------------
            # TEST 1: Reject negative wallet balance.
            # --------------------------------------------

            # Store the original wallet balance.
            original_balance = wallet.balance

            # Update the existing wallet instead of creating
            # another wallet for the same user.
            # This avoids false positives from uniqueness checks.
            with pytest.raises(IntegrityError) as exc_info:

                # Create a savepoint for the invalid operation.
                with session.begin_nested():

                    wallet.balance = Decimal("-1.00")

                    session.flush()

            # Verify the exact database constraint that failed.
            assert (
                exc_info.value.orig.diag.constraint_name
                == "ck_wallets_balance_range"
            )

            # Verify rollback preserved the original balance.
            session.refresh(wallet)

            assert wallet.balance == original_balance

            # --------------------------------------------
            # TEST 2: Reject duplicate initial wallet credit.
            # --------------------------------------------

            with pytest.raises(IntegrityError) as exc_info:

                # Isolate the invalid insert using a savepoint.
                with session.begin_nested():

                    duplicate_credit = Transaction(
                        wallet_id=wallet.id,
                        transaction_type="INITIAL_CREDIT",
                        total_amount=Decimal("1000.00000000"),
                    )

                    session.add(duplicate_credit)

                    session.flush()

            # Verify that the initial credit uniqueness
            # index rejected the duplicate transaction.
            assert (
                exc_info.value.orig.diag.constraint_name
                == "uq_transactions_initial_credit_wallet"
            )

            # Verify that only one initial credit remains.
            initial_credit_count = session.execute(
                text(
                    "SELECT COUNT(*) FROM transactions "
                    "WHERE wallet_id = :wallet_id "
                    "AND transaction_type = 'INITIAL_CREDIT'"
                ),
                {"wallet_id": wallet.id},
            ).scalar_one()

            assert initial_credit_count == 1

    finally:

        # Release connections to the isolated schema.
        if schema_engine is not None:
            schema_engine.dispose()

        try:
            # Remove only the schema created by this test.
            if schema_created:

                with admin_engine.connect() as connection:

                    # Recheck database identity before cleanup.
                    verify_connected_database_is_test(
                        connection,
                        test_db,
                        normal_db,
                    )

                    connection.execute(
                        text(
                            f'DROP SCHEMA IF EXISTS "{schema_name}" CASCADE'
                        )
                    )

        finally:
            # Always release administrative connections.
            admin_engine.dispose()
