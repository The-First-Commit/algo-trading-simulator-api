"""
Database Models Package

Import and register all database models.
"""

# Import User model
from app.models.user import User

# Import Wallet model
from app.models.wallet import Wallet

# Define publicly available models
__all__ = ["User", "Wallet"]