"""
Main Application Module

This module initializes the FastAPI application
and provides application and database health endpoints.
"""
from app.api.transactions import router as transactions_router
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from app.api.auth import router as auth_router
from app.core.config import get_settings
from app.db.database import get_engine
from app.api.portfolio import router as portfolio_router
from app.api.market import router as market_router
from app.api.trades import router as trades_router
from app.api.valuation import router as valuation_router
# Initialize the FastAPI application
app = FastAPI(
    title="Algorithmic Trading Simulator API",
    description="Stock and cryptocurrency trading simulation platform",
    version="1.0.0",
)

# Configure CORS using environment-driven origin list
cors_origins = get_settings().get_cors_origins_list()
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials="*" not in cors_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
)


@app.get("/health", tags=["Health"])
def health() -> dict[str, str]:
    """
    Check whether the FastAPI application is running.
    """

    return {
        "status": "ok"
    }


@app.get("/health/database", tags=["Health"])
def database_health() -> dict[str, str]:
    """
    Check whether PostgreSQL is available.

    Return HTTP 503 if the database is unavailable.
    """

    try:
        # Establish a database connection
        with get_engine().connect() as connection:

            # Execute a lightweight database test query
            connection.execute(text("SELECT 1"))

        # Return a successful database status
        return {
            "status": "ok"
        }

    except (SQLAlchemyError, RuntimeError, ValueError):

        # Avoid exposing internal database errors or credentials
        raise HTTPException(
            status_code=503,
            detail="Database unavailable",
        ) from None

# Register authentication endpoints
app.include_router(auth_router)

# Register portfolio endpoints
app.include_router(portfolio_router)

# Register market endpoints
app.include_router(market_router)
# Register paper trading endpoints
app.include_router(trades_router)

# Register authenticated transaction history endpoints
app.include_router(transactions_router)

# Register portfolio analytics endpoints
app.include_router(valuation_router)