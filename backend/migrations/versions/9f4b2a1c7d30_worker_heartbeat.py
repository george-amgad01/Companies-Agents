"""worker heartbeat

Revision ID: 9f4b2a1c7d30
Revises: 25310052880e
Create Date: 2026-12-20
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "9f4b2a1c7d30"
down_revision = "25310052880e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "leave_worker_heartbeats",
        sa.Column("worker_id", sa.String(length=120), primary_key=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_table("leave_worker_heartbeats")
