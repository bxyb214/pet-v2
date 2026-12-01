"""plans.completions：已完成的计划记录（摘要）

Revision ID: e2f3a4b5c6d7
Revises: c0d1e2f3a4b5
Create Date: 2026-12-01

词汇计划完成后记录一条摘要（计划代际 / 完成时间 / 天数），新建计划只清每日打卡，
不清这些记录，用于计划页展示「已完成 N 天打卡」。同步按代际并集，避免多设备重复计数。
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e2f3a4b5c6d7"
down_revision: str | Sequence[str] | None = "c0d1e2f3a4b5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("plans") as batch:
        batch.add_column(
            sa.Column("completions", sa.Text(), nullable=False, server_default="[]")
        )


def downgrade() -> None:
    with op.batch_alter_table("plans") as batch:
        batch.drop_column("completions")
