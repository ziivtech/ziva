"""Documents the agents write, and the state of approved work.

Revision ID: 0009
Revises: 0008
"""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

STATUS_CHECK = "objectives_status_check"
OLD_STATUSES = "'planning', 'awaiting_approval', 'approved', 'rejected', 'expired', 'failed'"
NEW_STATUSES = OLD_STATUSES + ", 'working', 'done'"

UPGRADE = (
    f"ALTER TABLE objectives DROP CONSTRAINT {STATUS_CHECK}",
    f"ALTER TABLE objectives ADD CONSTRAINT {STATUS_CHECK} CHECK (status IN ({NEW_STATUSES}))",
    "ALTER TABLE tasks ADD COLUMN error text",
    """
    CREATE TABLE documents (
        id           uuid        PRIMARY KEY,
        project_id   uuid        NOT NULL REFERENCES projects (id),
        objective_id uuid        NOT NULL REFERENCES objectives (id),
        task_id      uuid        NOT NULL UNIQUE REFERENCES tasks (id),
        run_id       uuid        NOT NULL REFERENCES agent_runs (id),
        agent        text        NOT NULL,
        title        text        NOT NULL,
        content      text        NOT NULL CHECK (char_length(content) BETWEEN 1 AND 200000),
        created_at   timestamptz NOT NULL
    )
    """,
    "CREATE INDEX documents_objective_idx ON documents (objective_id)",
)

DOWNGRADE = (
    "DROP TABLE documents",
    "ALTER TABLE tasks DROP COLUMN error",
    "UPDATE objectives SET status = 'approved' WHERE status IN ('working', 'done')",
    f"ALTER TABLE objectives DROP CONSTRAINT {STATUS_CHECK}",
    f"ALTER TABLE objectives ADD CONSTRAINT {STATUS_CHECK} CHECK (status IN ({OLD_STATUSES}))",
)


def upgrade() -> None:
    for statement in UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE:
        op.execute(statement)
