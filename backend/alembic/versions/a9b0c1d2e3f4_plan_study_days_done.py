"""plans.study_days_done：词汇计划学习完成天（与 days_done 测验完成分开）

Revision ID: a9b0c1d2e3f4
Revises: f3a4b5c6d7e8
Create Date: 2026-12-03

学习完成 = 当天每个非空词库都翻到最后一张。老数据默认空数组，
已有 days_done 的天继续按「测验完成」显示二星。
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a9b0c1d2e3f4"
down_revision: str | Sequence[str] | None = "f3a4b5c6d7e8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("plans") as batch:
        batch.add_column(
            sa.Column("study_days_done", sa.String(4096), nullable=False, server_default="[]")
        )


def downgrade() -> None:
    with op.batch_alter_table("plans") as batch:
        batch.drop_column("study_days_done")
