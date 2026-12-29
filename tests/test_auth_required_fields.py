"""
Authentication Required Fields Tests

Verifies that registration rejects requests
when mandatory fields are missing.
"""

import pytest

from fastapi.testclient import TestClient

from tests.test_registration import registration_environment, registration_data


def test_registration_rejects_missing_email(registration_environment):
    client, _ = registration_environment

    data = registration_data()
    data.pop("email")

    response = client.post("/auth/register", json=data)

    assert response.status_code == 422


def test_registration_rejects_missing_full_name(registration_environment):
    client, _ = registration_environment

    data = registration_data()
    data.pop("full_name")

    response = client.post("/auth/register", json=data)

    assert response.status_code == 422