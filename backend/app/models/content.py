"""英语 / 数学内容的人工修订：管理员在前台原位编辑，覆盖构建产物。

三张表都只存「被管理员改过的条目」，未改过的内容仍用静态 JSON：
- word_edits      按 (bank, word_id) 覆盖词库词条（词性 / 释义 / 音标 / 例句）
- listening_edits 按 (exam, test_no, part) 覆盖听力原文与字幕
- gaosi_edits     按 (lecture_no, question_id) 覆盖题干 / 答案 / 解析
"""
from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class WordEdit(Base):
    """词库词条覆盖；payload 为 JSON（pos/cn/phonetic/example/example_cn）。"""

    __tablename__ = "word_edits"
    __table_args__ = (UniqueConstraint("bank", "word_id", name="uq_word_edits_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bank: Mapped[str] = mapped_column(String(16), index=True)
    word_id: Mapped[str] = mapped_column(String(64))
    payload: Mapped[str] = mapped_column(Text, default="")
    updated_by: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class ListeningEdit(Base):
    """听力原文 / 字幕覆盖；payload 为 JSON（transcript + sentences）。"""

    __tablename__ = "listening_edits"
    __table_args__ = (
        UniqueConstraint("exam", "test_no", "part", name="uq_listening_edits_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam: Mapped[str] = mapped_column(String(8), index=True)
    test_no: Mapped[int] = mapped_column(Integer, index=True)
    part: Mapped[int] = mapped_column(Integer)
    payload: Mapped[str] = mapped_column(Text, default="")
    updated_by: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class GaosiEdit(Base):
    """高思题目覆盖；payload 为 JSON（text/items/answer/solution）。"""

    __tablename__ = "gaosi_edits"
    __table_args__ = (
        UniqueConstraint("lecture_no", "question_id", name="uq_gaosi_edits_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lecture_no: Mapped[int] = mapped_column(Integer, index=True)
    question_id: Mapped[str] = mapped_column(String(32))
    payload: Mapped[str] = mapped_column(Text, default="")
    updated_by: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)
