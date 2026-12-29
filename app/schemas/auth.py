"""
Authentication Schemas

Validates registration requests and defines
safe authentication response structures.
"""

from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    SecretStr,
    StringConstraints,
    field_validator,
)


class RegisterRequest(BaseModel):
    """
    Validate new user registration data.
    """

    # Reject unexpected fields
    model_config = ConfigDict(
        extra="forbid",
        hide_input_in_errors=True,
    )

    full_name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=2,
            max_length=150,
        ),
    ]

    email: EmailStr

    # Protect password from accidental display
    password: SecretStr

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value):
        """Normalize the email before validation."""

        if isinstance(value, str):
            return value.strip().lower()

        return value

    @field_validator("email")
    @classmethod
    def validate_email_length(cls, value):
        """Respect the database email length limit."""

        email = str(value).lower()

        if len(email) > 254:
            raise ValueError("Email is too long.")

        return email

    @field_validator("password")
    @classmethod
    def validate_password(cls, value):
        """Enforce password length limits."""

        plain_password = value.get_secret_value()

        if len(plain_password) < 15:
            raise ValueError(
                "Password must contain at least 15 characters."
            )

        if len(plain_password.encode("utf-8")) > 1024:
            raise ValueError("Password is too long.")

        return value


class UserResponse(BaseModel):
    """
    Public user information without password details.
    """

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: str
    is_active: bool
    created_at: datetime


class WalletResponse(BaseModel):
    """
    Public virtual wallet information.
    """

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    balance: Decimal
    currency: str


class RegisterResponse(BaseModel):
    """
    Successful registration response.
    """

    user: UserResponse
    wallet: WalletResponse