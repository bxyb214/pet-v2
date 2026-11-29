"""plans.banks / plans.bank_dims：词汇计划覆盖的词库与每个词库的测试题型（JSON）

Revision ID: d4e5f6a7b8c1
Revises: c3d4e5f6a7b8
Create Date: 2026-11-30

- banks：计划创建时勾选的词库 id；空数组 = 当前级别全部词库（老计划语义）。
- bank_dims：{词库 id: [题型]}；题型为 spell/w2m/m2w。
  缺省词库按该库默认题型解释（老计划语义）。
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d4e5f6a7b8c1"
down_revision: str | Sequence[str] | None = "c3d4e5f6a7b8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 老计划不指定词库/题型 → 空数组、空对象按「全部词库 + 各库默认题型」解释，无需回填
    with op.batch_alter_table("plans") as batch:
        batch.add_column(
            sa.Column("banks", sa.String(length=256), nullable=False, server_default="[]")
        )
        batch.add_column(
            sa.Column("bank_dims", sa.String(length=2048), nullable=False, server_default="{}")
        )


def downgrade() -> None:
    with op.batch_alter_table("plans") as batch:
        batch.drop_column("bank_dims")
        batch.drop_column("banks")
