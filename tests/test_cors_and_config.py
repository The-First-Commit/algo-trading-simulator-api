"""
Tests for application configuration and CORS middleware behavior.
"""

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import app


def test_cors_origins_parsing():
    """
    Verify comma-separated CORS origins are parsed and normalized cleanly.
    """

    settings = Settings(
        cors_origins=" https://staging.example.com/ , http://localhost:5173 , ",
    )

    assert settings.get_cors_origins_list() == [
        "https://staging.example.com",
        "http://localhost:5173",
    ]


def test_allowed_cors_origin_header():
    """
    Verify configured origins receive Access-Control-Allow-Origin headers.
    """

    get_settings.cache_clear()

    with TestClient(app) as client:
        response = client.get(
            "/health",
            headers={"Origin": "http://localhost:5173"},
        )

    assert response.status_code == 200
    assert (
        response.headers.get("access-control-allow-origin")
        == "http://localhost:5173"
    )


def test_disallowed_cors_origin_omitted():
    """
    Verify unapproved origins do not receive Access-Control-Allow-Origin headers.
    """

    with TestClient(app) as client:
        response = client.get(
            "/health",
            headers={"Origin": "https://untrusted.example.com"},
        )

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers
