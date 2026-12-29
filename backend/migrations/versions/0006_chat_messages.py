"""Chat messages between the CEO and ZIVA, per project.

Revision ID: 0006
Revises: 0005
"""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


UPGRADE = (
    """
    CREATE TABLE chat_messages (
        id          uuid        PRIMARY KEY,
        project_id  uuid        NOT NULL REFERENCES projects (id),
        role        text        NOT NULL CHECK (role IN ('ceo', 'ziva')),
        content     text        NOT NULL CHECK (char_length(content) <= 20000),
        run_id      uuid        REFERENCES agent_runs (id),
        error       text,
        created_at  timestamptz NOT NULL,
        -- Every ZIVA message comes from a run; the CEO's never do.
        CHECK ((role = 'ziva') = (run_id IS NOT NULL))
    )
    """,
    "CREATE INDEX chat_messages_project_created_idx ON chat_messages (project_id, created_at)",
)

DOWNGRADE = ("DROP TABLE chat_messages",)


def upgrade() -> None:
    for statement in UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE:
        op.execute(statement)
