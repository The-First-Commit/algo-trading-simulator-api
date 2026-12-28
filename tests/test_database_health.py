"""
Automated tests for the database health endpoint.
"""

from fastapi.testclient import TestClient
from sqlalchemy import create_engine

import app.main as main_module
from app.main import app


client = TestClient(app)


def test_database_health_success(monkeypatch):
    """
    Verify that the database health endpoint returns
    HTTP 200 when a database connection is available.
    """

    # Create an isolated in-memory test database
    engine = create_engine("sqlite:///:memory:")

    # Replace the application engine during this test
    monkeypatch.setattr(
        main_module,
        "get_engine",
        lambda: engine,
    )

    try:
        # Send an API request
        response = client.get("/health/database")

        # Verify successful response
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

    finally:
        # Release test database resources
        engine.dispose()


def test_database_health_failure(monkeypatch):
    """
    Verify that database unavailability returns HTTP 503.
    """

    def unavailable_database():
        # Simulate a database connection failure
        raise RuntimeError("Database connection failed")

    # Replace the normal database engine
    monkeypatch.setattr(
        main_module,
        "get_engine",
        unavailable_database,
    )

    # Send a request to the health endpoint
    response = client.get("/health/database")

    # Verify appropriate error handling
    assert response.status_code == 503
    assert response.json() == {
        "detail": "Database unavailable"
    }