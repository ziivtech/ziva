from alembic import command
from sqlalchemy import inspect

from app.db import get_engine
from tests.conftest import alembic_config


def table_names() -> set[str]:
    return set(inspect(get_engine()).get_table_names())


def test_migrations_downgrade_and_upgrade_cleanly() -> None:
    config = alembic_config()

    expected = {
        "audit_log",
        "users",
        "auth_sessions",
        "projects",
        "agent_runs",
        "tool_calls",
        "chat_messages",
        "objectives",
        "plans",
        "tasks",
        "approvals",
    }

    command.downgrade(config, "base")
    assert not expected & table_names()

    command.upgrade(config, "head")
    assert expected <= table_names()
