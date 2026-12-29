"""
Login Schemas

Validates login credentials and defines
the access token response.
"""

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    SecretStr,
    field_validator,
)


class LoginRequest(BaseModel):
    """
    Validate user login credentials.
    """

    model_config = ConfigDict(
        extra="forbid",
        hide_input_in_errors=True,
    )

    email: EmailStr
    password: SecretStr

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value):
        """Normalize the submitted email."""

        if isinstance(value, str):
            return value.strip().lower()

        return value

    @field_validator("email")
    @classmethod
    def validate_email_length(cls, value):

        email = str(value).lower()

        if len(email) > 254:
            raise ValueError("Email is too long.")

        return email

    @field_validator("password")
    @classmethod
    def validate_password(cls, value):
        """Reject empty or excessively large passwords."""

        password = value.get_secret_value()

        if not password:
            raise ValueError("Password is required.")

        if len(password.encode("utf-8")) > 1024:
            raise ValueError("Password is too long.")

        return value


class TokenResponse(BaseModel):
    """
    Successful authentication response.
    """

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    