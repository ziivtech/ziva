"""CEO account and sign-in sessions.

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


UPGRADE = (
    """
    CREATE TABLE users (
        id                    uuid        PRIMARY KEY,
        email                 text        NOT NULL UNIQUE CHECK (email = lower(email)),
        password_hash         text        NOT NULL,
        totp_secret_encrypted text        NOT NULL,
        totp_last_counter     bigint,
        failed_login_count    integer     NOT NULL DEFAULT 0,
        locked_until          timestamptz,
        created_at            timestamptz NOT NULL DEFAULT now()
    )
    """,
    # Milestone 1 allows exactly one account. Drop this index when more users arrive.
    "CREATE UNIQUE INDEX users_single_account ON users ((true))",
    """
    CREATE TABLE auth_sessions (
        id           uuid        PRIMARY KEY,
        user_id      uuid        NOT NULL REFERENCES users (id) ON DELETE CASCADE,
        token_hash   text        NOT NULL UNIQUE,
        created_at   timestamptz NOT NULL,
        last_seen_at timestamptz NOT NULL,
        expires_at   timestamptz NOT NULL,
        revoked_at   timestamptz,
        ip           text,
        user_agent   text
    )
    """,
    "CREATE INDEX auth_sessions_user_idx ON auth_sessions (user_id)",
)

DOWNGRADE = (
    "DROP TABLE auth_sessions",
    "DROP TABLE users",
)


def upgrade() -> None:
    for statement in UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE:
        op.execute(statement)
