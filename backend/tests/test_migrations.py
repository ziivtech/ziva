from alembic import command
from sqlalchemy import inspect

from app.db import get_engine
from tests.conftest import alembic_config


def table_names() -> set[str]:
    return set(inspect(get_engine()).get_table_names())


def test_migrations_downgrade_and_upgrade_cleanly() -> None:
    config = alembic_config()

    command.downgrade(config, "base")
    assert "audit_log" not in table_names()

    command.upgrade(config, "head")
    assert "audit_log" in table_names()
