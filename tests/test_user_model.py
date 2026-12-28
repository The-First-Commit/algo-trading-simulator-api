"""
Unit tests for the User database model.
"""

import pytest

from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.database import Base
from app.models.user import User


@pytest.fixture
def db_session():
    """
    Create an isolated test database for each test.
    """

    engine = create_engine("sqlite:///:memory:")

    # Create only the User table in the test database
    Base.metadata.create_all(
        engine,
        tables=[User.__table__],
    )

    with Session(engine) as session:
        yield session

    engine.dispose()


def test_create_user(db_session):
    """
    Verify that a user can be created successfully.
    """

    user = User(
        full_name="Test User",
        email="test@example.com",
        password_hash="test_only_hash",
    )

    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    assert user.id is not None
    assert user.email == "test@example.com"
    assert user.is_active is True
    assert user.created_at is not None


def test_duplicate_email(db_session):
    """
    Verify that duplicate email addresses are rejected.
    """

    first_user = User(
        full_name="First User",
        email="duplicate@example.com",
        password_hash="test_only_hash",
    )

    second_user = User(
        full_name="Second User",
        email="duplicate@example.com",
        password_hash="test_only_hash",
    )

    db_session.add(first_user)
    db_session.commit()

    db_session.add(second_user)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_uppercase_email_rejected(db_session):
    """
    Verify that the database rejects non-normalized emails.
    """

    user = User(
        full_name="Test User",
        email="TEST@example.com",
        password_hash="test_only_hash",
    )

    db_session.add(user)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()