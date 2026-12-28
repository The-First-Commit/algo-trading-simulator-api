-- Local PostgreSQL initialization script for Algorithmic Trading Simulator
-- Executed automatically when the container data volume is first initialized.
-- Note: POSTGRES_DB (trading_simulator) and POSTGRES_USER (trading_user) are
-- created by the official postgres image entrypoint via environment variables.

SELECT current_database() AS initialized_database, current_user AS active_role;
