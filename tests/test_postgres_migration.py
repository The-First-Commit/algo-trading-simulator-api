"""
PostgreSQL Migration and Concurrency Tests

Verifies committed Alembic migrations, immutable
transaction ledger, financial integrity constraints,
rollback behavior and concurrent user registration.
"""

import os

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import event, inspect, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.database import get_db, get_engine
from app.models import User, Wallet, Transaction


# ==========================================================
# POSTGRESQL INTEGRATION TEST CONFIGURATION
# ==========================================================

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_MIGRATION_TESTS") != "1",
    reason=(
        "Requires an explicitly configured, empty "
        "migration test database."
    ),
)


# ==========================================================
# DATABASE MIGRATION FIXTURE
# ==========================================================

@pytest.fixture(scope="module")
def migrated_engine():
    """
    Apply committed migrations to an isolated test database.

    Never execute migrations on the ordinary project database.
    """

    test_database = "trading_simulator_migration_test"

    # Verify the explicitly configured test database
    assert os.environ.get("DB_NAME") == test_database
    assert get_settings().db_name == test_database

    engine = get_engine()

    try:
        with engine.connect() as connection:

            # Confirm the actual connected database
            assert connection.scalar(
                text("SELECT current_database()")
            ) == test_database

            # Refuse to migrate an existing non-empty database
            assert inspect(connection).get_table_names(
                schema="public"
            ) == []

        # Apply the real committed Alembic migration
        command.upgrade(
            Config("alembic.ini"),
            "head",
        )

        with engine.connect() as connection:

            # Verify all required database tables
            expected_tables = {
                "alembic_version",
                "users",
                "wallets",
                "assets",
                "holdings",
                "transactions",
            }

            actual_tables = set(
                inspect(connection).get_table_names(
                    schema="public"
                )
            )

            assert actual_tables == expected_tables

            # Verify the committed migration revision
            assert connection.scalar(
                text(
                    "SELECT version_num "
                    "FROM alembic_version"
                )
            ) == "fa0f95be3f5d"

            # Verify immutable transaction ledger trigger
            assert connection.scalar(
                text(
                    "SELECT tgenabled FROM pg_trigger "
                    "WHERE tgname = 'trg_transactions_immutable' "
                    "AND tgrelid = 'transactions'::regclass"
                )
            ) == "O"

        yield engine

    finally:
        engine.dispose()


# ==========================================================
# FINANCIAL LEDGER TEST FIXTURE
# ==========================================================

@pytest.fixture
def ledger(migrated_engine):
    """
    Create isolated financial records for each test.

    Roll back all uncommitted records after execution.
    """

    with migrated_engine.connect() as connection:

        transaction = connection.begin()

        user_id = uuid4()
        wallet_id = uuid4()
        asset_id = uuid4()
        credit_id = uuid4()

        # Create a test user
        connection.execute(
            text(
                "INSERT INTO users "
                "(id, full_name, email, password_hash) "
                "VALUES "
                "(:id, 'Migration Test', :email, 'test-only-hash')"
            ),
            {
                "id": user_id,
                "email": f"{user_id}@example.test",
            },
        )

        # Create a virtual wallet
        connection.execute(
            text(
                "INSERT INTO wallets "
                "(id, user_id, balance) "
                "VALUES (:id, :user_id, 100)"
            ),
            {
                "id": wallet_id,
                "user_id": user_id,
            },
        )

        # Create a sample financial asset
        connection.execute(
            text(
                "INSERT INTO assets "
                "(id, symbol, name, asset_type, exchange) "
                "VALUES "
                "(:id, :symbol, 'Test Asset', 'STOCK', 'TEST')"
            ),
            {
                "id": asset_id,
                "symbol": f"T{asset_id.hex[:12].upper()}",
            },
        )

        # Record the initial wallet credit
        connection.execute(
            text(
                "INSERT INTO transactions "
                "(id, wallet_id, transaction_type, total_amount) "
                "VALUES "
                "(:id, :wallet, 'INITIAL_CREDIT', 100)"
            ),
            {
                "id": credit_id,
                "wallet": wallet_id,
            },
        )

        try:
            yield (
                connection,
                wallet_id,
                asset_id,
                credit_id,
            )

        finally:
            # Clean up temporary records
            if transaction.is_active:
                transaction.rollback()


# ==========================================================
# IMMUTABLE TRANSACTION LEDGER TESTS
# ==========================================================

@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE transactions SET total_amount = 101",
        "DELETE FROM transactions",
        "TRUNCATE transactions",
    ],
)
def test_committed_ledger_rejects_mutation(
    ledger,
    statement,
):
    """
    Prevent modification or deletion of ledger records.
    """

    connection, _, _, credit_id = ledger

    with pytest.raises(DBAPIError) as error:
        with connection.begin_nested():

            connection.execute(
                text(statement)
            )

    # Verify PostgreSQL rejected the operation
    assert error.value.orig.sqlstate == "55000"

    # Confirm the original credit remains unchanged
    assert connection.scalar(
        text(
            "SELECT total_amount FROM transactions "
            "WHERE id = :id"
        ),
        {"id": credit_id},
    ) == Decimal("100.00000000")


# ==========================================================
# FINANCIAL TRADE HELPER
# ==========================================================

def insert_trade(
    connection,
    wallet_id,
    asset_id,
    amount,
):
    """
    Insert a sample BUY transaction.
    """

    return connection.scalar(
        text(
            "INSERT INTO transactions "
            "(id, wallet_id, asset_id, transaction_type, "
            "quantity, unit_price, total_amount) "
            "VALUES "
            "(:id, :wallet, :asset, 'BUY', "
            ":quantity, :price, :amount) "
            "RETURNING total_amount"
        ),
        {
            "id": uuid4(),
            "wallet": wallet_id,
            "asset": asset_id,
            "quantity": Decimal("0.12345678"),
            "price": Decimal("2.00000000"),
            "amount": amount,
        },
    )


# ==========================================================
# DECIMAL PRECISION AND FINANCIAL INTEGRITY TESTS
# ==========================================================

def test_exact_decimal_amount(ledger):
    """
    Verify exact decimal precision for trade amounts.
    """

    connection, wallet, asset, _ = ledger

    amount = insert_trade(
        connection,
        wallet,
        asset,
        Decimal("0.24691356"),
    )

    assert amount == Decimal("0.24691356")


def test_duplicate_initial_credit(ledger):
    """
    Prevent duplicate initial wallet credits.
    """

    connection, wallet, _, _ = ledger

    with pytest.raises(IntegrityError) as error:
        with connection.begin_nested():

            connection.execute(
                text(
                    "INSERT INTO transactions "
                    "(id, wallet_id, transaction_type, "
                    "total_amount) "
                    "VALUES "
                    "(:id, :wallet, 'INITIAL_CREDIT', 100)"
                ),
                {
                    "id": uuid4(),
                    "wallet": wallet,
                },
            )

    assert error.value.orig.diag.constraint_name == (
        "uq_transactions_initial_credit_wallet"
    )


def test_negative_balance_rejected(ledger):
    """
    Prevent negative virtual wallet balances.
    """

    connection, wallet, _, _ = ledger

    with pytest.raises(IntegrityError) as error:
        with connection.begin_nested():

            connection.execute(
                text(
                    "UPDATE wallets SET balance = -1 "
                    "WHERE id = :wallet"
                ),
                {
                    "wallet": wallet,
                },
            )

    assert error.value.orig.diag.constraint_name == (
        "ck_wallets_balance_range"
    )


# ==========================================================
# ATOMIC TRANSACTION ROLLBACK TEST
# ==========================================================

def test_failed_trade_rolls_back_cash_and_ledger(ledger):
    """
    Verify that a failed trade rolls back both
    the wallet modification and ledger operation.
    """

    connection, wallet, asset, _ = ledger

    with pytest.raises(IntegrityError) as error:

        with connection.begin_nested():

            # Attempt to debit the wallet
            connection.execute(
                text(
                    "UPDATE wallets "
                    "SET balance = balance - 1 "
                    "WHERE id = :wallet"
                ),
                {
                    "wallet": wallet,
                },
            )

            # Insert an inconsistent transaction amount
            insert_trade(
                connection,
                wallet,
                asset,
                Decimal("1.00000000"),
            )

    # Verify the financial integrity constraint
    assert error.value.orig.diag.constraint_name == (
        "ck_transactions_amount_consistency"
    )

    # Confirm the wallet debit was rolled back
    assert connection.scalar(
        text(
            "SELECT balance FROM wallets "
            "WHERE id = :wallet"
        ),
        {
            "wallet": wallet,
        },
    ) == Decimal("100.00000000")

    # Confirm that no additional ledger record exists
    assert connection.scalar(
        text(
            "SELECT count(*) FROM transactions "
            "WHERE wallet_id = :wallet"
        ),
        {
            "wallet": wallet,
        },
    ) == 1


# ==========================================================
# CONCURRENT USER REGISTRATION TEST
# ==========================================================

def test_concurrent_registration(migrated_engine):
    """
    Verify simultaneous user registration requests
    using the same email address on PostgreSQL.

    Exactly one user, one wallet and one initial
    credit transaction must be created.
    """

    from app.main import app

    # Generate unique test account credentials
    email = f"race-{uuid4().hex[:12]}@example.com"

    data = {
        "full_name": "Concurrency Test User",
        "email": email,
        "password": "Concurrency-Test-Password!",
    }

    # Synchronize the two competing database inserts
    barrier = Barrier(2)

    def synchronize_inserts(
        mapper,
        connection,
        target,
    ):
        """
        Ensure both requests reach the insert operation.
        """

        if target.email == email:

            barrier.wait(timeout=15)

    def override_get_db():
        """
        Connect each request to the isolated test database.
        """

        with Session(migrated_engine) as session:

            yield session

    # Preserve any existing database dependency override
    previous_override = (
        app.dependency_overrides.get(get_db)
    )

    app.dependency_overrides[get_db] = override_get_db

    def register_account():
        """
        Execute an independent registration request.
        """

        with TestClient(app) as client:

            response = client.post(
                "/auth/register",
                json=data,
            )

            return response.status_code

    # Synchronize competing user inserts
    event.listen(
        User,
        "before_insert",
        synchronize_inserts,
    )

    try:

        # Execute simultaneous registration requests
        with ThreadPoolExecutor(
            max_workers=2
        ) as executor:

            first_request = executor.submit(
                register_account
            )

            second_request = executor.submit(
                register_account
            )

            results = [
                first_request.result(timeout=30),
                second_request.result(timeout=30),
            ]

        # Exactly one registration must succeed
        # The duplicate request must be rejected
        assert sorted(results) == [201, 409]

        # Verify the resulting database records
        with Session(migrated_engine) as db:

            # Confirm that exactly one account exists
            users = db.scalars(
                select(User).where(
                    User.email == email
                )
            ).all()

            assert len(users) == 1

            # Confirm that exactly one wallet exists
            wallets = db.scalars(
                select(Wallet).where(
                    Wallet.user_id == users[0].id
                )
            ).all()

            assert len(wallets) == 1

            # Verify the initial virtual balance
            assert wallets[0].balance == Decimal(
                "10000.00000000"
            )

            # Confirm that exactly one ledger entry exists
            credits = db.scalars(
                select(Transaction).where(
                    Transaction.wallet_id == wallets[0].id
                )
            ).all()

            assert len(credits) == 1

            assert credits[0].transaction_type == (
                "INITIAL_CREDIT"
            )

            # Confirm financial consistency
            assert credits[0].total_amount == (
                wallets[0].balance
            )

    finally:

        # Remove the synchronization listener
        event.remove(
            User,
            "before_insert",
            synchronize_inserts,
        )

        # Restore the original database dependency
        if previous_override is None:

            app.dependency_overrides.pop(
                get_db,
                None,
            )

        else:

            app.dependency_overrides[get_db] = (
                previous_override
            )


# ==========================================================
# CONCURRENT PAPER TRADING TESTS
# ==========================================================

from datetime import datetime, timezone

from app.models import Asset, Holding
from app.services.pricing import PriceQuote
from app.services.price_cache import CachedQuote
from app.services.trade_math import TradeCalculationError
from app.services.trade_execution import (
    execute_trade,
    DuplicateOrderError,
)


@pytest.fixture
def concurrent_trade_account(migrated_engine):
    """
    Create committed financial records in the
    disposable PostgreSQL migration test database.
    """

    user_id = uuid4()
    wallet_id = uuid4()
    asset_id = uuid4()
    symbol = f"T{asset_id.hex[:12].upper()}"

    with Session(migrated_engine) as db, db.begin():

        db.add(
            User(
                id=user_id,
                full_name="Trading Concurrency Test",
                email=f"{user_id}@example.test",
                password_hash="test-only-hash",
            )
        )
        db.flush()

        db.add_all([
            Wallet(
                id=wallet_id,
                user_id=user_id,
                balance=Decimal("10000"),
            ),
            Asset(
                id=asset_id,
                symbol=symbol,
                name="Concurrency Test Asset",
                asset_type="STOCK",
                exchange="TEST",
            ),
        ])
        db.flush()

        db.add(
            Transaction(
                wallet_id=wallet_id,
                transaction_type="INITIAL_CREDIT",
                total_amount=Decimal("10000"),
            )
        )

    return {
        "engine": migrated_engine,
        "user_id": user_id,
        "wallet_id": wallet_id,
        "asset_id": asset_id,
        "symbol": symbol,
    }


def execute_concurrent_test_trade(
    account,
    side,
    quantity,
    order_id,
):
    """
    Execute a trade using a deterministic test quote.
    No external API requests are required.
    """

    now = datetime.now(timezone.utc)

    quote = PriceQuote(
        symbol=account["symbol"],
        asset_type="STOCK",
        price=Decimal("100"),
        currency="USD",
        provider="Test Provider",
        data_type="END_OF_DAY",
        market_date=now.date(),
        market_timestamp=None,
        fetched_at=now,
    )

    return execute_trade(
        account["engine"],
        user_id=account["user_id"],
        asset_id=account["asset_id"],
        client_order_id=order_id,
        side=side,
        quantity=Decimal(quantity),
        expected_unit_price=Decimal("100"),
        expected_market_date=now.date(),
        cached_quote=CachedQuote(
            quote=quote,
            cache_status="PROVIDER",
        ),
    )


def run_competing_trades(
    account,
    side,
    quantity,
    order_ids,
):
    """
    Synchronize independent PostgreSQL transactions
    immediately before wallet row-lock acquisition.
    """

    engine = account["engine"]
    barrier = Barrier(2)

    def synchronize_wallet_lock(
        conn,
        cursor,
        statement,
        parameters,
        context,
        executemany,
    ):
        sql = " ".join(statement.upper().split())

        if (
            sql.startswith("SELECT")
            and "FROM WALLETS" in sql
        ):
            assert "FOR UPDATE" in sql

            cursor.execute(
                "SET LOCAL lock_timeout = '10s'"
            )

            barrier.wait(timeout=15)

    def worker(order_id):

        try:
            execute_concurrent_test_trade(
                account,
                side,
                quantity,
                order_id,
            )
            return "SUCCESS"

        except DuplicateOrderError:
            return "DUPLICATE_ORDER"

        except TradeCalculationError as error:
            return str(error)

    event.listen(
        engine,
        "before_cursor_execute",
        synchronize_wallet_lock,
    )

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:

            futures = [
                executor.submit(worker, order_id)
                for order_id in order_ids
            ]

            return [
                future.result(timeout=40)
                for future in futures
            ]

    finally:
        event.remove(
            engine,
            "before_cursor_execute",
            synchronize_wallet_lock,
        )


def assert_concurrent_financial_state(
    account,
    balance,
    quantity,
    cost_basis,
    transaction_types,
):
    """
    Verify committed cash, holdings and ledger records.
    """

    with Session(account["engine"]) as db:

        wallet = db.get(
            Wallet,
            account["wallet_id"],
        )

        holding = db.scalar(
            select(Holding).where(
                Holding.wallet_id == wallet.id,
                Holding.asset_id == account["asset_id"],
            )
        )

        transactions = db.scalars(
            select(Transaction).where(
                Transaction.wallet_id == wallet.id,
            )
        ).all()

        assert wallet.balance == Decimal(balance)

        assert holding is not None
        assert holding.quantity == Decimal(quantity)
        assert holding.cost_basis == Decimal(cost_basis)

        assert sorted(
            tx.transaction_type for tx in transactions
        ) == sorted(transaction_types)

        # Reconcile the ledger against the wallet balance.
        ledger_balance = sum(
            (
                -tx.total_amount
                if tx.transaction_type == "BUY"
                else tx.total_amount
            )
            for tx in transactions
        )

        assert ledger_balance == wallet.balance


def test_concurrent_buy_prevents_overspending(
    concurrent_trade_account,
):
    account = concurrent_trade_account

    results = run_competing_trades(
        account,
        side="BUY",
        quantity="60",
        order_ids=[uuid4(), uuid4()],
    )

    assert sorted(results) == sorted([
        "SUCCESS",
        "Insufficient wallet balance.",
    ])

    assert_concurrent_financial_state(
        account,
        balance="4000",
        quantity="60",
        cost_basis="6000",
        transaction_types=["INITIAL_CREDIT", "BUY"],
    )


def test_concurrent_sell_prevents_overselling(
    concurrent_trade_account,
):
    account = concurrent_trade_account

    execute_concurrent_test_trade(
        account,
        side="BUY",
        quantity="2",
        order_id=uuid4(),
    )

    results = run_competing_trades(
        account,
        side="SELL",
        quantity="2",
        order_ids=[uuid4(), uuid4()],
    )

    assert sorted(results) == sorted([
        "SUCCESS",
        "Insufficient asset quantity.",
    ])

    assert_concurrent_financial_state(
        account,
        balance="10000",
        quantity="0",
        cost_basis="0",
        transaction_types=[
            "INITIAL_CREDIT",
            "BUY",
            "SELL",
        ],
    )


def test_concurrent_duplicate_order_prevention(
    concurrent_trade_account,
):
    account = concurrent_trade_account
    order_id = uuid4()

    results = run_competing_trades(
        account,
        side="BUY",
        quantity="2",
        order_ids=[order_id, order_id],
    )

    assert sorted(results) == [
        "DUPLICATE_ORDER",
        "SUCCESS",
    ]

    assert_concurrent_financial_state(
        account,
        balance="9800",
        quantity="2",
        cost_basis="200",
        transaction_types=["INITIAL_CREDIT", "BUY"],
    )