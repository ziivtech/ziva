"""Objectives, the plans ZIVA drafts for them, their tasks, and approval requests.

Revision ID: 0007
Revises: 0006
"""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


UPGRADE = (
    """
    CREATE TABLE objectives (
        id          uuid        PRIMARY KEY,
        project_id  uuid        NOT NULL REFERENCES projects (id),
        text        text        NOT NULL CHECK (char_length(btrim(text)) BETWEEN 1 AND 2000),
        status      text        NOT NULL CHECK (status IN (
                        'planning', 'awaiting_approval', 'approved', 'rejected', 'failed')),
        error       text,
        created_by  text        NOT NULL CHECK (created_by IN ('ceo', 'ziva')),
        created_at  timestamptz NOT NULL
    )
    """,
    "CREATE INDEX objectives_project_created_idx ON objectives (project_id, created_at DESC)",
    """
    CREATE TABLE plans (
        id           uuid        PRIMARY KEY,
        objective_id uuid        NOT NULL UNIQUE REFERENCES objectives (id),
        project_id   uuid        NOT NULL REFERENCES projects (id),
        summary      text        NOT NULL,
        content      jsonb       NOT NULL,
        content_hash text        NOT NULL,
        run_id       uuid        NOT NULL REFERENCES agent_runs (id),
        created_at   timestamptz NOT NULL
    )
    """,
    # A plan is what the CEO approves, so it can never change after it is written.
    """
    CREATE FUNCTION plans_are_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        RAISE EXCEPTION 'plans cannot be changed or deleted';
    END
    $$
    """,
    """
    CREATE TRIGGER plans_immutable BEFORE UPDATE OR DELETE ON plans
    FOR EACH ROW EXECUTE FUNCTION plans_are_immutable()
    """,
    """
    CREATE TABLE tasks (
        id           uuid        PRIMARY KEY,
        plan_id      uuid        NOT NULL REFERENCES plans (id),
        objective_id uuid        NOT NULL REFERENCES objectives (id),
        project_id   uuid        NOT NULL REFERENCES projects (id),
        position     integer     NOT NULL CHECK (position >= 1),
        agent        text        NOT NULL,
        title        text        NOT NULL,
        brief        text        NOT NULL,
        done_when    text        NOT NULL,
        depends_on   integer[]   NOT NULL DEFAULT '{}',
        status       text        NOT NULL CHECK (status IN (
                         'proposed', 'waiting', 'running', 'done', 'failed', 'cancelled')),
        created_at   timestamptz NOT NULL,
        UNIQUE (plan_id, position)
    )
    """,
    """
    CREATE TABLE approvals (
        id           uuid        PRIMARY KEY,
        project_id   uuid        NOT NULL REFERENCES projects (id),
        objective_id uuid        REFERENCES objectives (id),
        kind         text        NOT NULL CHECK (kind IN ('plan')),
        subject_id   uuid        NOT NULL,
        title        text        NOT NULL,
        content_hash text        NOT NULL,
        status       text        NOT NULL CHECK (status IN (
                         'pending', 'approved', 'rejected', 'expired')),
        expires_at   timestamptz NOT NULL,
        decided_at   timestamptz,
        decided_by   uuid        REFERENCES users (id),
        created_at   timestamptz NOT NULL,
        UNIQUE (kind, subject_id),
        CHECK ((status IN ('pending', 'expired')) = (decided_at IS NULL))
    )
    """,
    "CREATE INDEX approvals_status_idx ON approvals (status, expires_at)",
)

DOWNGRADE = (
    "DROP TABLE approvals",
    "DROP TABLE tasks",
    "DROP TABLE plans",
    "DROP FUNCTION plans_are_immutable()",
    "DROP TABLE objectives",
)


def upgrade() -> None:
    for statement in UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE:
        op.execute(statement)
