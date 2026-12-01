"""内容人工修订：单词 / 听力 / 高思。学生读覆盖，管理员写覆盖。

静态 JSON 仍由 tools/build_* 生成；这里只保存「被改过的条目」，
前端加载静态数据后按业务键合并。清空 / DELETE 即恢复默认。
"""
import json
import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_admin
from app.db import get_db
from app.models.content import GaosiEdit, ListeningEdit, WordEdit
from app.models.user import User

router = APIRouter(prefix="/content", tags=["content"])

WORD_BANKS = {
    "bimo", "gaopin", "guding", "tongyi",
    "kword", "kcore", "kphrase", "ksyn",
    "jbimo", "jgaopin",
}
WORD_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
EXAMS = {"pet", "ket"}


def _dump(body: BaseModel) -> str:
    return json.dumps(body.model_dump(exclude_none=True), ensure_ascii=False)


def _load(raw: str) -> dict:
    try:
        data = json.loads(raw or "{}")
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _get_or_create(db: Session, model: type, **key: object) -> object:
    row = db.execute(select(model).filter_by(**key)).scalars().first()
    if row is None:
        row = model(**key)
        db.add(row)
    return row


# ---------------------------------------------------------------- 单词
class WordEditIn(BaseModel):
    pos: str = Field(default="", max_length=64)
    cn: str = Field(default="", max_length=512)
    phonetic: str = Field(default="", max_length=128)
    example: str = Field(default="", max_length=1024)
    example_cn: str = Field(default="", max_length=2048)


def _check_word_key(bank: str, word_id: str) -> None:
    if bank not in WORD_BANKS:
        raise HTTPException(400, "词库不存在")
    if not WORD_ID_RE.fullmatch(word_id):
        raise HTTPException(400, "词条 id 不合法")


def _word_out(row: WordEdit) -> dict:
    return {"bank": row.bank, "word_id": row.word_id, **_load(row.payload)}


@router.get("/words")
def list_word_edits(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    rows = db.execute(select(WordEdit).order_by(WordEdit.id)).scalars().all()
    return {"edits": [_word_out(r) for r in rows]}


@router.put("/words/{bank}/{word_id}")
def put_word_edit(
    bank: str,
    word_id: str,
    body: WordEditIn,
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    _check_word_key(bank, word_id)
    row = _get_or_create(db, WordEdit, bank=bank, word_id=word_id)
    row.payload = _dump(body)
    row.updated_by = user.id
    db.commit()
    db.refresh(row)
    return _word_out(row)


@router.delete("/words/{bank}/{word_id}")
def reset_word_edit(
    bank: str,
    word_id: str,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    _check_word_key(bank, word_id)
    row = db.execute(
        select(WordEdit).where(WordEdit.bank == bank, WordEdit.word_id == word_id)
    ).scalars().first()
    if row is not None:
        db.delete(row)
        db.commit()
    return {"bank": bank, "word_id": word_id, "deleted": True}


# ---------------------------------------------------------------- 听力
class SentenceIn(BaseModel):
    i: int = Field(ge=0, le=9999)
    text: str = Field(default="", max_length=2000)


class ListeningEditIn(BaseModel):
    transcript: str = Field(default="", max_length=100_000)
    sentences: list[SentenceIn] = Field(default_factory=list, max_length=500)


def _check_listening_key(exam: str, test_no: int, part: int | None = None) -> None:
    if exam not in EXAMS:
        raise HTTPException(400, "级别仅支持 pet / ket")
    if not 1 <= test_no <= 9999:
        raise HTTPException(400, "套题号不合法")
    if part is not None and not 1 <= part <= 9:
        raise HTTPException(400, "Part 不合法")


def _listening_out(row: ListeningEdit) -> dict:
    return {"test_no": row.test_no, "part": row.part, **_load(row.payload)}


@router.get("/listening/{exam}")
def list_listening_edits(
    exam: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    _check_listening_key(exam, 1)
    rows = db.execute(
        select(ListeningEdit)
        .where(ListeningEdit.exam == exam)
        .order_by(ListeningEdit.test_no, ListeningEdit.part)
    ).scalars().all()
    return {"edits": [_listening_out(r) for r in rows]}


@router.put("/listening/{exam}/{test_no}/{part}")
def put_listening_edit(
    exam: str,
    test_no: int,
    part: int,
    body: ListeningEditIn,
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    _check_listening_key(exam, test_no, part)
    row = _get_or_create(db, ListeningEdit, exam=exam, test_no=test_no, part=part)
    row.payload = _dump(body)
    row.updated_by = user.id
    db.commit()
    db.refresh(row)
    return {"exam": exam, **_listening_out(row)}


@router.delete("/listening/{exam}/{test_no}/{part}")
def reset_listening_edit(
    exam: str,
    test_no: int,
    part: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    _check_listening_key(exam, test_no, part)
    row = db.execute(
        select(ListeningEdit).where(
            ListeningEdit.exam == exam,
            ListeningEdit.test_no == test_no,
            ListeningEdit.part == part,
        )
    ).scalars().first()
    if row is not None:
        db.delete(row)
        db.commit()
    return {"exam": exam, "test_no": test_no, "part": part, "deleted": True}


# ---------------------------------------------------------------- 高思
class GaosiItemIn(BaseModel):
    index: int | None = None
    text: str = Field(default="", max_length=2000)


class GaosiSolutionIn(BaseModel):
    knowledge: str = Field(default="", max_length=5000)
    analysis: str = Field(default="", max_length=5000)
    steps: list[str] = Field(default_factory=list, max_length=50)
    verification: str = Field(default="", max_length=5000)


class GaosiSlotIn(BaseModel):
    """题干里的一个答案占位：填空（可多个可接受答案）或选择（选项 + 正确项）。"""

    id: str = Field(min_length=1, max_length=64)
    kind: Literal["blank", "choice"] = "blank"
    answers: list[str] = Field(default_factory=list, max_length=20)
    options: list[str] = Field(default_factory=list, max_length=10)
    correct: int = Field(default=0, ge=0, le=9)


class GaosiStemIn(BaseModel):
    """富文本题干；html 中每个 data-gaosi-slot 对应 slots 里的一项。"""

    html: str = Field(default="", max_length=20_000)
    slots: list[GaosiSlotIn] = Field(default_factory=list, max_length=50)


class GaosiEditIn(BaseModel):
    text: str = Field(default="", max_length=5000)
    items: list[GaosiItemIn] = Field(default_factory=list, max_length=50)
    answer: list[str] = Field(default_factory=list, max_length=20)
    solution: GaosiSolutionIn = Field(default_factory=GaosiSolutionIn)
    stem: GaosiStemIn | None = None


SLOT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
SLOT_ATTR_RE = re.compile(r'data-gaosi-slot="([^"]*)"')
DANGEROUS_HTML_RE = re.compile(
    r"<\s*(script|style|iframe|object|embed|form|input|textarea|select|button|svg|math)\b"
    r"|\son\w+\s*=|javascript\s*:",
    re.IGNORECASE,
)


def _check_gaosi_stem(stem: GaosiStemIn) -> None:
    html = stem.html.strip()
    if not html:
        raise HTTPException(400, "题干不能为空")
    if DANGEROUS_HTML_RE.search(html):
        raise HTTPException(400, "题干含有不支持的标签或脚本")
    ids = [slot.id for slot in stem.slots]
    if len(ids) != len(set(ids)):
        raise HTTPException(400, "答案占位 id 重复")
    for slot_id in ids:
        if not SLOT_ID_RE.fullmatch(slot_id):
            raise HTTPException(400, "答案占位 id 不合法")
        if html.count(f'data-gaosi-slot="{slot_id}"') != 1:
            raise HTTPException(400, "答案占位与题干不一致")
    if set(SLOT_ATTR_RE.findall(html)) != set(ids):
        raise HTTPException(400, "答案占位与题干不一致")
    for slot in stem.slots:
        if any(len(answer) > 1000 for answer in slot.answers):
            raise HTTPException(400, "答案过长")
        if any(len(option) > 500 for option in slot.options):
            raise HTTPException(400, "选项过长")
        if slot.kind == "choice":
            if len(slot.options) < 2 or any(not option.strip() for option in slot.options):
                raise HTTPException(400, "选择题至少需要两个选项")
            if slot.correct >= len(slot.options):
                raise HTTPException(400, "选择题正确选项不存在")


def _check_gaosi_body(body: GaosiEditIn) -> None:
    if any(len(step) > 5000 for step in body.solution.steps):
        raise HTTPException(400, "解析步骤过长")
    if any(len(ans) > 1000 for ans in body.answer):
        raise HTTPException(400, "答案过长")
    if body.stem is not None:
        _check_gaosi_stem(body.stem)


def _gaosi_out(row: GaosiEdit) -> dict:
    return {"question_id": row.question_id, **_load(row.payload)}


@router.get("/gaosi/{lecture_no}")
def list_gaosi_edits(
    lecture_no: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not 1 <= lecture_no <= 9999:
        raise HTTPException(400, "讲次号不合法")
    rows = db.execute(
        select(GaosiEdit).where(GaosiEdit.lecture_no == lecture_no).order_by(GaosiEdit.id)
    ).scalars().all()
    return {"edits": [_gaosi_out(r) for r in rows]}


@router.put("/gaosi/{lecture_no}/{question_id}")
def put_gaosi_edit(
    lecture_no: int,
    question_id: str,
    body: GaosiEditIn,
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    if not 1 <= lecture_no <= 9999:
        raise HTTPException(400, "讲次号不合法")
    if not WORD_ID_RE.fullmatch(question_id):
        raise HTTPException(400, "题号不合法")
    _check_gaosi_body(body)
    row = _get_or_create(db, GaosiEdit, lecture_no=lecture_no, question_id=question_id)
    row.payload = _dump(body)
    row.updated_by = user.id
    db.commit()
    db.refresh(row)
    return {"lecture_no": lecture_no, **_gaosi_out(row)}


@router.delete("/gaosi/{lecture_no}/{question_id}")
def reset_gaosi_edit(
    lecture_no: int,
    question_id: str,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    if not 1 <= lecture_no <= 9999:
        raise HTTPException(400, "讲次号不合法")
    if not WORD_ID_RE.fullmatch(question_id):
        raise HTTPException(400, "题号不合法")
    row = db.execute(
        select(GaosiEdit).where(
            GaosiEdit.lecture_no == lecture_no,
            GaosiEdit.question_id == question_id,
        )
    ).scalars().first()
    if row is not None:
        db.delete(row)
        db.commit()
    return {"lecture_no": lecture_no, "question_id": question_id, "deleted": True}
