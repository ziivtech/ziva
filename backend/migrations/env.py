"""Alembic environment. Migrations are hand-written; the URL comes from DATABASE_URL."""

from alembic import context

from app.db import get_engine

if context.is_offline_mode():
    raise RuntimeError("Offline (SQL script) migrations are not supported.")

with get_engine().connect() as connection:
    context.configure(connection=connection, target_metadata=None)
    with context.begin_transaction():
        context.run_migrations()
