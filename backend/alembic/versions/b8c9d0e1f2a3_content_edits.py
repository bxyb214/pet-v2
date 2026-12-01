"""内容人工修订：word_edits / listening_edits / gaosi_edits

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
Create Date: 2026-12-01

管理员在前台原位修订英语词条 / 听力原文 / 高思题目，按业务键覆盖静态 JSON。
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b8c9d0e1f2a3"
down_revision: Union[str, Sequence[str], None] = "a7b8c9d0e1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "word_edits",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("bank", sa.String(length=16), nullable=False),
        sa.Column("word_id", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("updated_by", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("bank", "word_id", name="uq_word_edits_key"),
    )
    op.create_index("ix_word_edits_bank", "word_edits", ["bank"])

    op.create_table(
        "listening_edits",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("exam", sa.String(length=8), nullable=False),
        sa.Column("test_no", sa.Integer(), nullable=False),
        sa.Column("part", sa.Integer(), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("updated_by", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("exam", "test_no", "part", name="uq_listening_edits_key"),
    )
    op.create_index("ix_listening_edits_exam", "listening_edits", ["exam"])
    op.create_index("ix_listening_edits_test_no", "listening_edits", ["test_no"])

    op.create_table(
        "gaosi_edits",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("lecture_no", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("updated_by", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lecture_no", "question_id", name="uq_gaosi_edits_key"),
    )
    op.create_index("ix_gaosi_edits_lecture_no", "gaosi_edits", ["lecture_no"])


def downgrade() -> None:
    op.drop_index("ix_gaosi_edits_lecture_no", table_name="gaosi_edits")
    op.drop_table("gaosi_edits")
    op.drop_index("ix_listening_edits_test_no", table_name="listening_edits")
    op.drop_index("ix_listening_edits_exam", table_name="listening_edits")
    op.drop_table("listening_edits")
    op.drop_index("ix_word_edits_bank", table_name="word_edits")
    op.drop_table("word_edits")
