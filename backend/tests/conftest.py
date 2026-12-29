"""Test setup: every test runs against the separate test database, never the app database."""

import os

if "TEST_DATABASE_URL" not in os.environ:
    raise RuntimeError("TEST_DATABASE_URL is not set. Run tests with docker compose (see README).")
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]

from collections.abc import Iterator  # noqa: E402

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db import get_engine  # noqa: E402

ALEMBIC_INI = os.path.join(os.path.dirname(__file__), "..", "alembic.ini")


def alembic_config() -> Config:
    return Config(ALEMBIC_INI)


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> None:
    """Start from an empty schema and apply every migration once per test run."""
    with get_engine().begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    command.upgrade(alembic_config(), "head")


@pytest.fixture
def db_session() -> Iterator[Session]:
    """A session whose work is rolled back after the test, leaving the database clean."""
    connection = get_engine().connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
