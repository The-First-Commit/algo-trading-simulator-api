"""
Authentication Service

Handles user registration, virtual wallet creation
and initial financial ledger entries.
"""

from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import User, Wallet, Transaction
from app.schemas.auth import (
    RegisterRequest,
    RegisterResponse,
    UserResponse,
    WalletResponse,
)


# Default simulated trading balance
INITIAL_BALANCE = Decimal("10000.00000000")


class DuplicateEmailError(Exception):
    """Raised when an email is already registered."""


def is_duplicate_email_error(error: IntegrityError) -> bool:
    """
    Identify duplicate email constraint violations.

    Supports PostgreSQL and SQLite test databases.
    """

    diagnostic = getattr(error.orig, "diag", None)

    if getattr(
        diagnostic,
        "constraint_name",
        None,
    ) == "uq_users_email":
        return True

    # Support isolated SQLite tests
    return (
        getattr(error.orig, "sqlite_errorname", None)
        == "SQLITE_CONSTRAINT_UNIQUE"
        and str(error.orig)
        == "UNIQUE constraint failed: users.email"
    )


def register_user(
    db: Session,
    data: RegisterRequest,
) -> RegisterResponse:
    """
    Register a user and create a virtual trading account.

    User, wallet and initial credit must succeed together.
    """

    # Hash the password before opening the transaction
    password_hash = hash_password(
        data.password.get_secret_value()
    )

    try:
        # Start a single atomic database transaction
        with db.begin():

            # Create the user account
            user = User(
                full_name=data.full_name,
                email=str(data.email),
                password_hash=password_hash,
            )

            db.add(user)

            # Generate user ID without committing
            db.flush()

            # Create the user's virtual wallet
            wallet = Wallet(
                user_id=user.id,
                balance=INITIAL_BALANCE,
                currency="USD",
            )

            db.add(wallet)
            db.flush()

            # Record the initial virtual money credit
            initial_credit = Transaction(
                wallet_id=wallet.id,
                transaction_type="INITIAL_CREDIT",
                total_amount=INITIAL_BALANCE,
            )

            db.add(initial_credit)

            # Verify all pending database constraints
            db.flush()

            # Prepare safe response without credentials
            response = RegisterResponse(
                user=UserResponse.model_validate(user),
                wallet=WalletResponse.model_validate(wallet),
            )

        # Return only after successful commit
        return response

    except IntegrityError as error:

        # The transaction context has already rolled back
        if is_duplicate_email_error(error):
            raise DuplicateEmailError(
                "Email is already registered."
            ) from None

        raise