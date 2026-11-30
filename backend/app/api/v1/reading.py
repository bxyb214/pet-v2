"""阅读全文人工修订：管理员富文本编辑，学生端读取覆盖后的内容。"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_admin
from app.db import get_db
from app.models.reading import ReadingText
from app.models.user import User
from app.services.reading_edit import is_blank, sanitize_html

router = APIRouter(prefix="/reading/full", tags=["reading"])

EXAMS = {"pet", "ket"}
MAX_HTML = 200_000


class TextIn(BaseModel):
    html: str = Field(default="", max_length=MAX_HTML)


def _key(exam: str, test_no: int, part: int | None = None) -> None:
    if exam not in EXAMS:
        raise HTTPException(400, "级别仅支持 pet / ket")
    if test_no < 1 or test_no > 9999:
        raise HTTPException(400, "套题号不合法")
    if part is not None and not 1 <= part <= 6:
        raise HTTPException(400, "Part 只能是 1-6")


def _out(row: ReadingText) -> dict:
    return {
        "exam": row.exam,
        "test_no": row.test_no,
        "part": row.part,
        "html": row.html,
        "updated_at": row.updated_at.isoformat() if row.updated_at else "",
    }


@router.get("/{exam}/{test_no}")
def get_texts(
    exam: str,
    test_no: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """返回该套已被管理员覆盖的 Part（未覆盖的 Part 用离线生成的默认正文）。"""
    _key(exam, test_no)
    rows = db.execute(
        select(ReadingText).where(ReadingText.exam == exam, ReadingText.test_no == test_no)
    ).scalars().all()
    return {"parts": {str(r.part): r.html for r in rows}}


@router.put("/{exam}/{test_no}/{part}")
def put_text(
    exam: str,
    test_no: int,
    part: int,
    body: TextIn,
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    _key(exam, test_no, part)
    try:
        html = sanitize_html(body.html)
    except ValueError:
        raise HTTPException(400, "内容过长")
    row = db.execute(
        select(ReadingText).where(
            ReadingText.exam == exam, ReadingText.test_no == test_no, ReadingText.part == part
        )
    ).scalars().first()
    if is_blank(html):
        # 清空内容视为恢复默认
        if row is not None:
            db.delete(row)
            db.commit()
        return {"exam": exam, "test_no": test_no, "part": part, "html": "", "updated_at": ""}
    if row is None:
        row = ReadingText(exam=exam, test_no=test_no, part=part, html=html, updated_by=user.id)
        db.add(row)
    else:
        row.html = html
        row.updated_by = user.id
    db.commit()
    db.refresh(row)
    return _out(row)


@router.delete("/{exam}/{test_no}/{part}")
def reset_text(
    exam: str,
    test_no: int,
    part: int,
    _user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    _key(exam, test_no, part)
    row = db.execute(
        select(ReadingText).where(
            ReadingText.exam == exam, ReadingText.test_no == test_no, ReadingText.part == part
        )
    ).scalars().first()
    if row is not None:
        db.delete(row)
        db.commit()
    return {"exam": exam, "test_no": test_no, "part": part, "html": "", "updated_at": ""}
