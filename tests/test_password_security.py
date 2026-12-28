
"""
Password Security Test Cases

Verify secure password hashing, password verification,
random salts and safe handling of invalid inputs.
"""

import pytest

from app.core.security import (
    MAX_PASSWORD_BYTES,
    hash_password,
    verify_password,
)


# Sample credentials used only for automated testing.
TEST_PASSWORD = "Example-Test-Password@123"


@pytest.fixture(scope="module")
def stored_password_hash():
    """
    Generate a reusable password hash for the verification tests.
    """

    return hash_password(TEST_PASSWORD)


def test_password_hashing(stored_password_hash):
    """
    Verify the stored password is hashed
    and the original password is accepted.
    """

    assert stored_password_hash != TEST_PASSWORD

    assert stored_password_hash.startswith("$argon2id$")

    assert verify_password(
        TEST_PASSWORD,
        stored_password_hash,
    ) is True


def test_incorrect_password_rejected(stored_password_hash):
    """
    Verify an incorrect password is rejected.
    """

    assert verify_password(
        "Incorrect-Test-Password",
        stored_password_hash,
    ) is False


def test_password_hashes_use_unique_salts(
    stored_password_hash,
):
    """
    Verify the same password generates different hashes
    because each hash uses a random salt.
    """

    second_hash = hash_password(TEST_PASSWORD)

    assert stored_password_hash != second_hash

    assert verify_password(
        TEST_PASSWORD,
        second_hash,
    ) is True


@pytest.mark.parametrize(
    "invalid_hash",
    [
        "not-a-password-hash",
        "$argon2id$invalid",
    ],
)
def test_invalid_hash_rejected(invalid_hash):
    """
    Verify malformed or unsupported hashes
    do not cause authentication failures to crash the application.
    """

    assert verify_password(
        TEST_PASSWORD,
        invalid_hash,
    ) is False


@pytest.mark.parametrize(
    "invalid_password",
    [
        "",
        "a" * (MAX_PASSWORD_BYTES + 1),
    ],
)
def test_invalid_password_rejected(
    invalid_password,
    stored_password_hash,
):
    """
    Verify empty and excessively large passwords
    are rejected safely.
    """

    with pytest.raises(ValueError):
        hash_password(invalid_password)

    assert verify_password(
        invalid_password,
        stored_password_hash,
    ) is False
