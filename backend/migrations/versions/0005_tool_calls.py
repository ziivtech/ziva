"""Tool calls: every tool call an agent makes, allowed or denied, with its result and cost.

Revision ID: 0005
Revises: 0004
"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


UPGRADE = (
    """
    CREATE TABLE tool_calls (
        id          uuid          PRIMARY KEY,
        run_id      uuid          NOT NULL REFERENCES agent_runs (id),
        project_id  uuid          NOT NULL REFERENCES projects (id),
        agent       text          NOT NULL,
        tool        text          NOT NULL,
        arguments   jsonb         NOT NULL,
        status      text          NOT NULL CHECK (status IN (
                        'running', 'succeeded', 'failed', 'denied', 'limit_reached')),
        cost_usd    numeric(12,6) NOT NULL DEFAULT 0 CHECK (cost_usd >= 0),
        result      text,
        error       text,
        started_at  timestamptz   NOT NULL,
        finished_at timestamptz,
        CHECK ((status = 'running') = (finished_at IS NULL))
    )
    """,
    "CREATE INDEX tool_calls_run_idx ON tool_calls (run_id, started_at)",
    "CREATE INDEX tool_calls_project_started_idx ON tool_calls (project_id, started_at DESC)",
)

DOWNGRADE = ("DROP TABLE tool_calls",)


def upgrade() -> None:
    for statement in UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE:
        op.execute(statement)
