
"""
Authentication Required Fields Tests

Verifies that registration rejects requests
when mandatory fields are missing.
"""

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tests.test_registration import registration_environment, registration_data
from app.models import User, Wallet, Transaction


@pytest.mark.parametrize(
    "missing_field",
    ["email", "full_name", "password"],
)
def test_registration_rejects_missing_required_fields(
    registration_environment,
    missing_field,
):
    client, engine = registration_environment

    data = registration_data()
    data.pop(missing_field)

    response = client.post("/auth/register", json=data)

    # Verify validation response
    assert response.status_code == 422

    errors = response.json()["detail"]

    # Verify the correct missing field is identified
    assert any(
        error["loc"][-1] == missing_field
        for error in errors
    )

    # Verify failed registration creates no database records
    with Session(engine) as session:
        user_count = session.scalar(
            select(func.count()).select_from(User)
        )
        wallet_count = session.scalar(
            select(func.count()).select_from(Wallet)
        )
        transaction_count = session.scalar(
            select(func.count()).select_from(Transaction)
        )

    assert user_count == 0
    assert wallet_count == 0
    assert transaction_count == 0
