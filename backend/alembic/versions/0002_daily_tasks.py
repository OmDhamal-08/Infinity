"""Add daily task recurrence columns to tasks table.

Revision ID: 0002_daily_tasks
Revises: 0001_initial_tasks_and_sync
Create Date: 2026-12-09
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_daily_tasks"
down_revision: str | Sequence[str] | None = "0001_initial_tasks_and_sync"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.add_column(
            sa.Column("recurrence", sa.String(length=16), nullable=False, server_default="none")
        )
        batch_op.add_column(sa.Column("recurrence_date", sa.String(length=10), nullable=True))
    op.create_index("ix_tasks_recurrence_deleted", "tasks", ["recurrence", "deleted_at"])


def downgrade() -> None:
    op.drop_index("ix_tasks_recurrence_deleted", table_name="tasks")
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_column("recurrence_date")
        batch_op.drop_column("recurrence")
