
"""
Application Security Module

Provides secure password hashing and verification
using the Argon2 password hashing algorithm.
"""

from pwdlib import PasswordHash
from pwdlib.exceptions import (
    HashVerificationError,
    UnknownHashError,
)


# Initialize the recommended secure password hashing algorithm.
password_hasher = PasswordHash.recommended()

# Limit password input size to prevent excessive processing.
MAX_PASSWORD_BYTES = 1024


def hash_password(plain_password: str) -> str:
    """
    Convert a plain-text password into a secure Argon2 hash.

    The original password must never be stored in the database.
    """

    # Reject empty or excessively large passwords.
    if (
        not plain_password
        or len(plain_password.encode("utf-8")) > MAX_PASSWORD_BYTES
    ):
        raise ValueError(
            "Password must contain between 1 and 1024 UTF-8 bytes"
        )

    # Generate a secure salted password hash.
    return password_hasher.hash(plain_password)


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    """
    Verify whether an entered password matches
    the password hash stored in the database.
    """

    try:
        # Reject invalid password inputs.
        if (
            not plain_password
            or len(plain_password.encode("utf-8")) > MAX_PASSWORD_BYTES
            or not hashed_password
        ):
            return False

        # Compare the entered password with the stored hash.
        return password_hasher.verify(
            plain_password,
            hashed_password,
        )

    except (
        UnknownHashError,
        HashVerificationError,
        ValueError,
    ):
        # Reject unsupported or malformed password hashes safely.
        return False
