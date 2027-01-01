"""
Market Explorer API Tests

Verify authentication, catalog retrieval,
search, filtering, pagination and asset visibility.
"""

from uuid import uuid4

import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.db.database import Base, get_db
from app.main import app
from app.models import Asset
from app.services.asset_catalog import seed_assets
from datetime import date, datetime, timezone
from decimal import Decimal

from app.services.price_cache import (
    CachedQuote,
    get_price_cache,
)

from app.services.pricing import (
    PriceQuote,
    PricingError,
)

@pytest.fixture
def market_environment():
    """Prepare an isolated market database."""

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(engine)

    # Initialize test assets
    with Session(engine) as session:
        seed_assets(session)
        session.commit()

    settings = Settings(
        _env_file=None,
        jwt_secret_key="ab" * 32,
        jwt_algorithm="HS256",
        access_token_expire_minutes=30,
    )

    def override_get_db():
        with Session(engine) as session:
            yield session

    previous_overrides = app.dependency_overrides.copy()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: settings

    try:
        with TestClient(app) as client:

            registration = client.post(
                "/auth/register",
                json={
                    "full_name": "Market Test User",
                    "email": "market@example.com",
                    "password": "Market-test-password-2026!",
                },
            )

            assert registration.status_code == 201

            login = client.post(
                "/auth/login",
                json={
                    "email": "market@example.com",
                    "password": "Market-test-password-2026!",
                },
            )

            assert login.status_code == 200

            headers = {
                "Authorization": (
                    f"Bearer {login.json()['access_token']}"
                )
            }

            yield client, engine, headers

    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)
        engine.dispose()


def test_market_assets(market_environment):
    """Retrieve all 14 supported assets."""

    client, _, headers = market_environment

    response = client.get(
        "/market/assets",
        headers=headers,
    )

    assert response.status_code == 200
    assert len(response.json()) == 14


@pytest.mark.parametrize(
    "asset_type, expected_count",
    [
        ("STOCK", 8),
        ("CRYPTO", 6),
    ],
)
def test_market_category_filter(
    market_environment,
    asset_type,
    expected_count,
):
    """Return only assets from the selected category."""

    client, _, headers = market_environment

    response = client.get(
        "/market/assets",
        params={"asset_type": asset_type},
        headers=headers,
    )

    assert response.status_code == 200

    assets = response.json()

    assert len(assets) == expected_count

    assert all(
        asset["asset_type"] == asset_type
        for asset in assets
    )


@pytest.mark.parametrize(
    "search",
    ["apple", "aapl", "APPLE"],
)
def test_market_search(
    market_environment,
    search,
):
    """Search assets without case sensitivity."""

    client, _, headers = market_environment

    response = client.get(
        "/market/assets",
        params={"search": search},
        headers=headers,
    )

    assert response.status_code == 200
    assert len(response.json()) == 1

    assert response.json()[0]["symbol"] == "AAPL"


def test_market_requires_authentication(
    market_environment,
):
    """Reject unauthenticated requests."""

    client, _, _ = market_environment

    response = client.get("/market/assets")

    assert response.status_code == 401


def test_market_pagination(market_environment):
    """Verify bounded and stable pagination."""

    client, _, headers = market_environment

    first = client.get(
        "/market/assets",
        params={"limit": 5, "offset": 0},
        headers=headers,
    )

    second = client.get(
        "/market/assets",
        params={"limit": 5, "offset": 5},
        headers=headers,
    )

    assert first.status_code == 200
    assert second.status_code == 200

    first_ids = {
        asset["id"] for asset in first.json()
    }

    second_ids = {
        asset["id"] for asset in second.json()
    }

    assert len(first_ids) == 5
    assert len(second_ids) == 5
    assert first_ids.isdisjoint(second_ids)


def test_market_asset_details(market_environment):
    """Retrieve a single asset by its UUID."""

    client, _, headers = market_environment

    assets = client.get(
        "/market/assets",
        headers=headers,
    ).json()

    asset = assets[0]

    response = client.get(
        f"/market/assets/{asset['id']}",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json() == asset


def test_market_unknown_asset(market_environment):
    """Return 404 for unknown assets."""

    client, _, headers = market_environment

    response = client.get(
        f"/market/assets/{uuid4()}",
        headers=headers,
    )

    assert response.status_code == 404


def test_market_invalid_category(market_environment):
    """Reject unsupported asset types."""

    client, _, headers = market_environment

    response = client.get(
        "/market/assets",
        params={"asset_type": "INVALID"},
        headers=headers,
    )

    assert response.status_code == 422


def test_market_inactive_asset_hidden(
    market_environment,
):
    """Inactive assets must not appear in the market."""

    client, engine, headers = market_environment

    with Session(engine) as session:

        asset = session.scalar(
            select(Asset).where(
                Asset.symbol == "BTC"
            )
        )

        asset_id = str(asset.id)

        asset.is_active = False

        session.commit()

    response = client.get(
        "/market/assets",
        headers=headers,
    )

    assert response.status_code == 200
    assert len(response.json()) == 13

    assert all(
        item["symbol"] != "BTC"
        for item in response.json()
    )

    details = client.get(
        f"/market/assets/{asset_id}",
        headers=headers,
    )

    assert details.status_code == 404
class FakeQuoteCache:
    """Provide isolated quote responses without external calls."""

    def __init__(self, status="PROVIDER", fail=False):

        self.status = status
        self.fail = fail
        self.calls = 0

    async def get_quote(self, symbol, asset_type):

        self.calls += 1

        if self.fail:
            raise PricingError("Provider unavailable.")

        quote = PriceQuote(
            symbol=symbol,
            asset_type=asset_type,
            price=Decimal("150.12345678"),
            currency="USD",
            provider="Test Provider",
            data_type="END_OF_DAY",
            market_date=date(2026, 12, 30),
            market_timestamp=None,
            fetched_at=datetime(
                2026, 12, 31,
                tzinfo=timezone.utc,
            ),
        )

        return CachedQuote(
            quote=quote,
            cache_status=self.status,
        )


def find_apple_asset(client, headers):
    """Retrieve the test asset identifier."""

    response = client.get(
        "/market/assets",
        params={"search": "AAPL"},
        headers=headers,
    )

    assert response.status_code == 200

    return response.json()[0]["id"]


@pytest.mark.parametrize(
    "cache_status",
    ["PROVIDER", "CACHED", "STALE"],
)
def test_market_quote_response(
    market_environment,
    monkeypatch,
    cache_status,
):
    """Verify precise prices and transparent cache status."""

    client, _, headers = market_environment

    cache = FakeQuoteCache(status=cache_status)

    monkeypatch.setitem(
        app.dependency_overrides,
        get_price_cache,
        lambda: cache,
    )

    asset_id = find_apple_asset(client, headers)

    response = client.get(
        f"/market/assets/{asset_id}/quote",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["asset_id"] == asset_id
    assert data["symbol"] == "AAPL"

    assert Decimal(data["price"]) == Decimal(
        "150.12345678"
    )

    assert data["currency"] == "USD"
    assert data["cache_status"] == cache_status
    assert data["data_type"] == "END_OF_DAY"
    assert data["market_date"] == "2026-12-30"
    assert data["market_timestamp"] is None

    assert response.headers["Cache-Control"] == "no-store"
    assert cache.calls == 1


def test_quote_provider_failure(
    market_environment,
    monkeypatch,
):
    """Handle unavailable market prices safely."""

    client, _, headers = market_environment

    cache = FakeQuoteCache(fail=True)

    monkeypatch.setitem(
        app.dependency_overrides,
        get_price_cache,
        lambda: cache,
    )

    asset_id = find_apple_asset(client, headers)

    response = client.get(
        f"/market/assets/{asset_id}/quote",
        headers=headers,
    )

    assert response.status_code == 503


def test_quote_unknown_asset(
    market_environment,
    monkeypatch,
):
    """Reject unknown assets before contacting the provider."""

    client, _, headers = market_environment

    cache = FakeQuoteCache()

    monkeypatch.setitem(
        app.dependency_overrides,
        get_price_cache,
        lambda: cache,
    )

    response = client.get(
        f"/market/assets/{uuid4()}/quote",
        headers=headers,
    )

    assert response.status_code == 404
    assert cache.calls == 0


def test_quote_requires_authentication(
    market_environment,
    monkeypatch,
):
    """Reject unauthorized quote requests."""

    client, _, headers = market_environment

    cache = FakeQuoteCache()

    monkeypatch.setitem(
        app.dependency_overrides,
        get_price_cache,
        lambda: cache,
    )

    asset_id = find_apple_asset(client, headers)

    response = client.get(
        f"/market/assets/{asset_id}/quote"
    )

    assert response.status_code == 401
    assert cache.calls == 0
