"""阅读全文人工修订：reading_texts

Revision ID: a7b8c9d0e1f2
Revises: f6a7b8c9d0e1
Create Date: 2026-11-30

管理员在全文页用富文本修订 OCR 原文，按 (exam, test_no, part) 覆盖离线生成的默认正文。
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a7b8c9d0e1f2"
down_revision: Union[str, Sequence[str], None] = "f6a7b8c9d0e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "reading_texts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("exam", sa.String(length=8), nullable=False),
        sa.Column("test_no", sa.Integer(), nullable=False),
        sa.Column("part", sa.Integer(), nullable=False),
        sa.Column("html", sa.Text(), nullable=False),
        sa.Column("updated_by", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("exam", "test_no", "part", name="uq_reading_texts_key"),
    )
    op.create_index("ix_reading_texts_exam", "reading_texts", ["exam"])
    op.create_index("ix_reading_texts_test_no", "reading_texts", ["test_no"])


def downgrade() -> None:
    op.drop_index("ix_reading_texts_test_no", table_name="reading_texts")
    op.drop_index("ix_reading_texts_exam", table_name="reading_texts")
    op.drop_table("reading_texts")
