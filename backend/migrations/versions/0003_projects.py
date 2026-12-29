"""Projects.

Revision ID: 0003
Revises: 0002
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


UPGRADE = (
    """
    CREATE TABLE projects (
        id          uuid        PRIMARY KEY,
        name        text        NOT NULL CHECK (char_length(btrim(name)) BETWEEN 1 AND 120),
        description text        NOT NULL DEFAULT '' CHECK (char_length(description) <= 2000),
        created_by  uuid        NOT NULL REFERENCES users (id),
        created_at  timestamptz NOT NULL DEFAULT now()
    )
    """,
    # Two projects with the same name (ignoring case) would be easy to confuse.
    "CREATE UNIQUE INDEX projects_name_unique ON projects (lower(name))",
    "CREATE INDEX projects_created_at_idx ON projects (created_at DESC)",
)

DOWNGRADE = ("DROP TABLE projects",)


def upgrade() -> None:
    for statement in UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE:
        op.execute(statement)
