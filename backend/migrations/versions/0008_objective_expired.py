"""Objectives whose plan approval expired before the CEO decided.

Revision ID: 0008
Revises: 0007
"""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

STATUS_CHECK = "objectives_status_check"


def upgrade() -> None:
    op.execute(f"ALTER TABLE objectives DROP CONSTRAINT {STATUS_CHECK}")
    op.execute(
        f"""
        ALTER TABLE objectives ADD CONSTRAINT {STATUS_CHECK} CHECK (status IN (
            'planning', 'awaiting_approval', 'approved', 'rejected', 'expired', 'failed'))
        """
    )


def downgrade() -> None:
    op.execute("UPDATE objectives SET status = 'rejected' WHERE status = 'expired'")
    op.execute(f"ALTER TABLE objectives DROP CONSTRAINT {STATUS_CHECK}")
    op.execute(
        f"""
        ALTER TABLE objectives ADD CONSTRAINT {STATUS_CHECK} CHECK (status IN (
            'planning', 'awaiting_approval', 'approved', 'rejected', 'failed'))
        """
    )
