"""阅读全文的人工修订（管理员富文本编辑，覆盖离线生成的原文）。"""
from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class ReadingText(Base):
    """按 (exam, test_no, part) 保存管理员编辑后的富文本 HTML。"""

    __tablename__ = "reading_texts"
    __table_args__ = (UniqueConstraint("exam", "test_no", "part", name="uq_reading_texts_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam: Mapped[str] = mapped_column(String(8), index=True)  # pet / ket
    test_no: Mapped[int] = mapped_column(Integer, index=True)
    part: Mapped[int] = mapped_column(Integer)
    html: Mapped[str] = mapped_column(Text, default="")
    updated_by: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)
