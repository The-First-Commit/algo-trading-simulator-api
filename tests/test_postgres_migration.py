"""Verify the committed Alembic schema against an isolated PostgreSQL database."""

import os
from decimal import Decimal
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.core.config import get_settings
from app.db.database import get_engine


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_MIGRATION_TESTS") != "1",
    reason="Requires an explicitly configured, empty migration test database.",
)


@pytest.fixture(scope="module")
def migrated_engine():
    # Fail closed: never run migrations on the ordinary project database.
    test_database = "trading_simulator_migration_test"
    assert os.environ.get("DB_NAME") == test_database
    assert get_settings().db_name == test_database
    engine = get_engine()

    try:
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT current_database()")) == test_database
            assert inspect(connection).get_table_names(schema="public") == []

        # Exercise the real committed revision, not metadata.create_all().
        command.upgrade(Config("alembic.ini"), "head")
        with engine.connect() as connection:
            assert set(inspect(connection).get_table_names(schema="public")) == {
                "alembic_version", "users", "wallets", "assets", "holdings", "transactions"
            }
            assert connection.scalar(text("SELECT version_num FROM alembic_version")) == (
                "fa0f95be3f5d"
            )
            assert connection.scalar(text(
                "SELECT tgenabled FROM pg_trigger "
                "WHERE tgname = 'trg_transactions_immutable' "
                "AND tgrelid = 'transactions'::regclass"
            )) == "O"
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def ledger(migrated_engine):
    # Every test uses its own uncommitted records; rollback also cleans them up.
    with migrated_engine.connect() as connection:
        transaction = connection.begin()
        user_id, wallet_id, asset_id, credit_id = (uuid4() for _ in range(4))
        connection.execute(text(
            "INSERT INTO users (id, full_name, email, password_hash) "
            "VALUES (:id, 'Migration Test', :email, 'test-only-hash')"
        ), {"id": user_id, "email": f"{user_id}@example.test"})
        connection.execute(text(
            "INSERT INTO wallets (id, user_id, balance) "
            "VALUES (:id, :user_id, 100)"
        ), {"id": wallet_id, "user_id": user_id})
        connection.execute(text(
            "INSERT INTO assets (id, symbol, name, asset_type, exchange) "
            "VALUES (:id, :symbol, 'Test Asset', 'STOCK', 'TEST')"
        ), {"id": asset_id, "symbol": f"T{asset_id.hex[:12].upper()}"})
        connection.execute(text(
            "INSERT INTO transactions (id, wallet_id, transaction_type, total_amount) "
            "VALUES (:id, :wallet, 'INITIAL_CREDIT', 100)"
        ), {"id": credit_id, "wallet": wallet_id})

        try:
            yield connection, wallet_id, asset_id, credit_id
        finally:
            if transaction.is_active:
                transaction.rollback()


@pytest.mark.parametrize("statement", [
    "UPDATE transactions SET total_amount = 101",
    "DELETE FROM transactions",
    "TRUNCATE transactions",
])
def test_committed_ledger_rejects_mutation(ledger, statement):
    connection, _, _, credit_id = ledger
    with pytest.raises(DBAPIError) as error, connection.begin_nested():
        connection.execute(text(statement))
    assert error.value.orig.sqlstate == "55000"
    assert connection.scalar(text(
        "SELECT total_amount FROM transactions WHERE id = :id"
    ), {"id": credit_id}) == Decimal("100.00000000")


def insert_trade(connection, wallet_id, asset_id, amount):
    return connection.scalar(text(
        "INSERT INTO transactions "
        "(id, wallet_id, asset_id, transaction_type, quantity, unit_price, total_amount) "
        "VALUES (:id, :wallet, :asset, 'BUY', :quantity, :price, :amount) "
        "RETURNING total_amount"
    ), {
        "id": uuid4(), "wallet": wallet_id, "asset": asset_id,
        "quantity": Decimal("0.12345678"), "price": Decimal("2.00000000"),
        "amount": amount,
    })


def test_exact_decimal_amount(ledger):
    connection, wallet, asset, _ = ledger
    assert insert_trade(connection, wallet, asset, Decimal("0.24691356")) == (
        Decimal("0.24691356")
    )


def test_duplicate_initial_credit(ledger):
    connection, wallet, _, _ = ledger
    with pytest.raises(IntegrityError) as error, connection.begin_nested():
        connection.execute(text(
            "INSERT INTO transactions (id, wallet_id, transaction_type, total_amount) "
            "VALUES (:id, :wallet, 'INITIAL_CREDIT', 100)"
        ), {"id": uuid4(), "wallet": wallet})
    assert error.value.orig.diag.constraint_name == "uq_transactions_initial_credit_wallet"


def test_negative_balance_rejected(ledger):
    connection, wallet, _, _ = ledger
    with pytest.raises(IntegrityError) as error, connection.begin_nested():
        connection.execute(text(
            "UPDATE wallets SET balance = -1 WHERE id = :wallet"
        ), {"wallet": wallet})
    assert error.value.orig.diag.constraint_name == "ck_wallets_balance_range"


def test_failed_trade_rolls_back_cash_and_ledger(ledger):
    connection, wallet, asset, _ = ledger
    with pytest.raises(IntegrityError) as error, connection.begin_nested():
        connection.execute(text(
            "UPDATE wallets SET balance = balance - 1 WHERE id = :wallet"
        ), {"wallet": wallet})
        insert_trade(connection, wallet, asset, Decimal("1.00000000"))
    assert error.value.orig.diag.constraint_name == "ck_transactions_amount_consistency"
    assert connection.scalar(text(
        "SELECT balance FROM wallets WHERE id = :wallet"
    ), {"wallet": wallet}) == Decimal("100.00000000")
    assert connection.scalar(text(
        "SELECT count(*) FROM transactions WHERE wallet_id = :wallet"
    ), {"wallet": wallet}) == 1
