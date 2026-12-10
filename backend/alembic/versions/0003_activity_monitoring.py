"""Add local activity monitoring sessions and classification rules tables.

Revision ID: 0003_activity_monitoring
Revises: 0002_daily_tasks
Create Date: 2026-12-10
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_activity_monitoring"
down_revision: str | Sequence[str] | None = "0002_daily_tasks"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "activity_sessions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("subject", sa.String(length=240), nullable=False),
        sa.Column("identifier", sa.String(length=240), nullable=False),
        sa.Column("category", sa.String(length=24), nullable=False, server_default="unknown"),
        sa.Column("browser", sa.String(length=24), nullable=True),
        sa.Column("window_title", sa.String(length=240), nullable=True),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_activity_sessions_started_at", "activity_sessions", ["started_at"])
    op.create_index(
        "ix_activity_sessions_kind_started",
        "activity_sessions",
        ["kind", "started_at"],
    )
    op.create_index("ix_activity_sessions_identifier", "activity_sessions", ["identifier"])

    op.create_table(
        "activity_rules",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("pattern", sa.String(length=240), nullable=False),
        sa.Column("category", sa.String(length=24), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_activity_rules_kind_pattern",
        "activity_rules",
        ["kind", "pattern"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_activity_rules_kind_pattern", table_name="activity_rules")
    op.drop_table("activity_rules")
    op.drop_index("ix_activity_sessions_identifier", table_name="activity_sessions")
    op.drop_index("ix_activity_sessions_kind_started", table_name="activity_sessions")
    op.drop_index("ix_activity_sessions_started_at", table_name="activity_sessions")
    op.drop_table("activity_sessions")
