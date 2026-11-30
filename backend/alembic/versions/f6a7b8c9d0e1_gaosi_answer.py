"""高思答案权限：管理员按用户开通

Revision ID: f6a7b8c9d0e1
Revises: d4e5f6a7b8c1
Create Date: 2026-11-30

新增 users.gaosi_answer_enabled，默认关闭；管理员在「用户与额度」开通后，
该用户才能在高思错题步骤完成后查看正确答案与完整解析。
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f6a7b8c9d0e1"
down_revision: Union[str, Sequence[str], None] = "d4e5f6a7b8c1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("gaosi_answer_enabled", sa.Boolean(), nullable=False, server_default=sa.text("0")),
    )


def downgrade() -> None:
    op.drop_column("users", "gaosi_answer_enabled")
