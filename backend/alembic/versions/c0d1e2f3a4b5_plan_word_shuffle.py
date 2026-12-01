"""plans.word_shuffle：词汇计划是否打乱单词顺序

Revision ID: c0d1e2f3a4b5
Revises: b8c9d0e1f2a3
Create Date: 2026-12-01

- true：创建计划时把参与计划的每个词库整体确定性打散后再按天数切分，
  每天分到的单词集合随机；打散用 plan_updated_at 作种子，刷新/换设备不变。
- false（默认）：保持词库原顺序切分，老计划行为不变。
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c0d1e2f3a4b5"
down_revision: str | Sequence[str] | None = "b8c9d0e1f2a3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("plans") as batch:
        batch.add_column(
            sa.Column("word_shuffle", sa.Boolean(), nullable=False, server_default=sa.false())
        )


def downgrade() -> None:
    with op.batch_alter_table("plans") as batch:
        batch.drop_column("word_shuffle")
