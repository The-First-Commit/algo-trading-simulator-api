"""
User Database Model

Stores registered user accounts and authentication
information for the trading simulator.
"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    String,
    UniqueConstraint,
    Uuid,
    func,
    true,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class User(Base):
    """
    Represents a registered trading simulator user.
    """

    # PostgreSQL table name
    __tablename__ = "users"

    # Database-level integrity constraints
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        CheckConstraint(
            "email = lower(email)",
            name="ck_users_email_lowercase",
        ),
    )

    # Unique user identifier
    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4,
    )

    # User's full name
    full_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    # Unique email used for authentication
    email: Mapped[str] = mapped_column(
        String(254),
        nullable=False,
    )

    # Store only hashed passwords
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    # Indicates whether the account is active
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    # Record the account creation timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )