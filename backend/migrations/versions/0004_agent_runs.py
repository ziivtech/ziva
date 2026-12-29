"""Agent runs: one row per agent run, with its tokens, cost and outcome.

Revision ID: 0004
Revises: 0003
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


UPGRADE = (
    """
    CREATE TABLE agent_runs (
        id                 uuid          PRIMARY KEY,
        project_id         uuid          NOT NULL REFERENCES projects (id),
        objective_id       uuid,
        task_id            uuid,
        agent              text          NOT NULL,
        agent_version      text          NOT NULL,
        model              text          NOT NULL,
        status             text          NOT NULL CHECK (status IN (
                               'running', 'succeeded', 'failed', 'limit_reached',
                               'budget_refused', 'model_refused')),
        cost_limit_usd     numeric(12,6) NOT NULL CHECK (cost_limit_usd >= 0),
        cost_usd           numeric(12,6) NOT NULL DEFAULT 0 CHECK (cost_usd >= 0),
        price_version      text          NOT NULL,
        requests           integer       NOT NULL DEFAULT 0,
        input_tokens       integer       NOT NULL DEFAULT 0,
        output_tokens      integer       NOT NULL DEFAULT 0,
        cache_write_tokens integer       NOT NULL DEFAULT 0,
        cache_read_tokens  integer       NOT NULL DEFAULT 0,
        result             text,
        error              text,
        started_at         timestamptz   NOT NULL,
        finished_at        timestamptz,
        CHECK ((status = 'running') = (finished_at IS NULL))
    )
    """,
    "CREATE INDEX agent_runs_project_started_idx ON agent_runs (project_id, started_at DESC)",
    "CREATE INDEX agent_runs_started_idx ON agent_runs (started_at)",
    "CREATE INDEX agent_runs_objective_idx ON agent_runs (objective_id)"
    " WHERE objective_id IS NOT NULL",
    "CREATE INDEX agent_runs_task_idx ON agent_runs (task_id) WHERE task_id IS NOT NULL",
)

DOWNGRADE = ("DROP TABLE agent_runs",)


def upgrade() -> None:
    for statement in UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE:
        op.execute(statement)
