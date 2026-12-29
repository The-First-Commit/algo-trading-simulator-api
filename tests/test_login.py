"""
Login and Protected Profile Tests

Verifies credential validation, JWT authentication,
inactive accounts and protected endpoint access.
"""

from uuid import uuid4

import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.tokens import create_access_token
from app.db.database import Base, get_db
from app.main import app
from app.models import User


TEST_EMAIL = "login@example.com"
TEST_PASSWORD = "Test-only login password!"


@pytest.fixture
def auth_environment():
    """
    Prepare an isolated authentication database.
    """

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(engine)

    settings = Settings(
        _env_file=None,
        jwt_secret_key="ab" * 32,
        jwt_algorithm="HS256",
        access_token_expire_minutes=30,
    )

    def override_get_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: settings

    try:
        with TestClient(app) as client:

            # Register an isolated test account
            registration = client.post(
                "/auth/register",
                json={
                    "full_name": "Login Test User",
                    "email": TEST_EMAIL,
                    "password": TEST_PASSWORD,
                },
            )

            assert registration.status_code == 201

            yield client, engine, settings

    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_settings, None)
        engine.dispose()


def login_user(client):
    """
    Login using valid test credentials.
    """

    response = client.post(
        "/auth/login",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 200

    return response.json()["access_token"]


def deactivate_user(engine):
    """
    Mark the test account as inactive.
    """

    with Session(engine) as session:

        user = session.scalar(
            select(User).where(
                User.email == TEST_EMAIL
            )
        )

        user.is_active = False
        session.commit()


def test_successful_login(auth_environment):

    client, _, _ = auth_environment

    response = client.post(
        "/auth/login",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 200

    body = response.json()

    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 1800
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize(
    "email,password",
    [
        (TEST_EMAIL, "Incorrect password"),
        ("unknown@example.com", TEST_PASSWORD),
    ],
)
def test_invalid_credentials(
    auth_environment,
    email,
    password,
):

    client, _, _ = auth_environment

    response = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": password,
        },
    )

    assert response.status_code == 401

    assert response.json()["detail"] == (
        "Invalid email or password."
    )


def test_inactive_user_login_rejected(auth_environment):

    client, engine, _ = auth_environment

    deactivate_user(engine)

    response = client.post(
        "/auth/login",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 401


def test_invalid_login_request(auth_environment):

    client, _, _ = auth_environment

    response = client.post(
        "/auth/login",
        json={
            "email": TEST_EMAIL,
            "password": "",
        },
    )

    assert response.status_code == 422


def test_authenticated_profile(auth_environment):

    client, _, _ = auth_environment

    token = login_user(client)

    response = client.get(
        "/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200

    assert response.json()["email"] == TEST_EMAIL
    assert "password_hash" not in response.json()


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer invalid-token"},
    ],
)
def test_unauthorized_profile(
    auth_environment,
    headers,
):

    client, _, _ = auth_environment

    response = client.get(
        "/auth/me",
        headers=headers,
    )

    assert response.status_code == 401


def test_unknown_user_token_rejected(auth_environment):

    client, _, settings = auth_environment

    token = create_access_token(
        uuid4(),
        settings,
    )

    response = client.get(
        "/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 401


def test_inactive_user_token_rejected(auth_environment):

    client, engine, _ = auth_environment

    token = login_user(client)

    deactivate_user(engine)

    response = client.get(
        "/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 401