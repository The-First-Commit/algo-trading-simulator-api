"""
Alembic Migration Environment

Connects database migrations with the application's
SQLAlchemy models and PostgreSQL configuration.
"""

from logging.config import fileConfig

from alembic import context

from app.db.database import Base, get_engine

# Import all models to register their database metadata.
import app.models


# Access Alembic configuration.
config = context.config


# Configure migration logging.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)


# Register application database metadata.
# Alembic uses this to detect schema changes.
target_metadata = Base.metadata


def run_migrations_offline():
    """
    Generate PostgreSQL migration SQL without
    connecting to a running database.
    """

    context.configure(
        dialect_name="postgresql",
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    """
    Apply migrations using the application's
    configured PostgreSQL database engine.
    """

    # Reuse existing database connection settings.
    engine = get_engine()

    # Open a database connection.
    with engine.connect() as connection:

        # Register the connection and model metadata.
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
        )

        # Execute migrations inside a transaction.
        with context.begin_transaction():
            context.run_migrations()


# Select offline or online migration mode.
if context.is_offline_mode():
    run_migrations_offline()

else:
    run_migrations_online()