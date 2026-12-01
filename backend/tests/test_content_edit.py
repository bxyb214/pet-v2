"""内容人工修订 API：单词 / 听力 / 高思覆盖的读写与权限。"""
from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.main import app
from app.models.user import InviteCode

client = TestClient(app)

_ADMIN_HEAD: dict[str, str] = {}
_USER_HEAD: dict[str, str] = {}


def _setup() -> None:
    db = SessionLocal()
    db.add(InviteCode(code="C-INVITE"))
    db.commit()
    db.close()
    r = client.post(
        "/api/v1/auth/claim",
        json={"username": "cadmin", "password": "pet-test-pass", "invite_code": "C-INVITE"},
    )
    assert r.status_code == 201, r.text
    _ADMIN_HEAD.update({"Authorization": f"Bearer {r.json()['access_token']}"})

    db = SessionLocal()
    db.add(InviteCode(code="C-INVITE-2"))
    db.commit()
    db.close()
    r2 = client.post(
        "/api/v1/auth/register",
        json={"username": "cuser", "password": "pet-test-pass", "invite_code": "C-INVITE-2"},
    )
    assert r2.status_code == 201, r2.text
    _USER_HEAD.update({"Authorization": f"Bearer {r2.json()['access_token']}"})


def test_word_edit_roundtrip():
    _setup()
    body = {
        "pos": "n.",
        "cn": "住处；膳宿",
        "phonetic": "/əˌkɒməˈdeɪʃn/",
        "example": "We need to book our accommodation.",
        "example_cn": "我们需要预订住宿。",
    }
    r = client.put("/api/v1/content/words/bimo/b0", headers=_ADMIN_HEAD, json=body)
    assert r.status_code == 200, r.text
    assert r.json()["word_id"] == "b0"
    assert r.json()["cn"] == "住处；膳宿"

    # 学生也能读到覆盖内容
    got = client.get("/api/v1/content/words", headers=_USER_HEAD)
    assert got.status_code == 200
    assert got.json()["edits"] == [{"bank": "bimo", "word_id": "b0", **body}]

    # 恢复默认后不再返回
    assert (
        client.delete("/api/v1/content/words/bimo/b0", headers=_ADMIN_HEAD).status_code == 200
    )
    assert client.get("/api/v1/content/words", headers=_USER_HEAD).json() == {"edits": []}


def test_word_edit_validation_and_permission():
    _setup()
    body = {"pos": "", "cn": "x", "phonetic": "", "example": "", "example_cn": ""}
    assert (
        client.put("/api/v1/content/words/nope/b0", headers=_ADMIN_HEAD, json=body).status_code
        == 400
    )
    assert (
        client.put("/api/v1/content/words/bimo/bad%20id", headers=_ADMIN_HEAD, json=body).status_code
        == 400
    )
    assert client.put("/api/v1/content/words/bimo/b0", headers=_USER_HEAD, json=body).status_code == 403
    assert client.delete("/api/v1/content/words/bimo/b0", headers=_USER_HEAD).status_code == 403


def test_listening_edit_roundtrip():
    _setup()
    body = {
        "transcript": "Boy: Hello.\nGirl: Hi.",
        "sentences": [{"i": 0, "text": "Boy: Hello."}, {"i": 1, "text": "Girl: Hi."}],
    }
    r = client.put("/api/v1/content/listening/pet/1/1", headers=_ADMIN_HEAD, json=body)
    assert r.status_code == 200, r.text
    assert r.json()["transcript"] == body["transcript"]

    got = client.get("/api/v1/content/listening/pet", headers=_USER_HEAD)
    assert got.status_code == 200
    assert got.json()["edits"] == [{"test_no": 1, "part": 1, **body}]
    assert client.get("/api/v1/content/listening/ket", headers=_USER_HEAD).json() == {"edits": []}

    assert (
        client.delete("/api/v1/content/listening/pet/1/1", headers=_ADMIN_HEAD).status_code == 200
    )
    assert client.get("/api/v1/content/listening/pet", headers=_USER_HEAD).json() == {"edits": []}


def test_listening_edit_validation():
    _setup()
    assert (
        client.put("/api/v1/content/listening/fce/1/1", headers=_ADMIN_HEAD, json={}).status_code
        == 400
    )
    assert (
        client.put("/api/v1/content/listening/pet/1/99", headers=_ADMIN_HEAD, json={}).status_code
        == 400
    )
    assert client.put("/api/v1/content/listening/pet/1/1", headers=_USER_HEAD, json={}).status_code == 403


def test_gaosi_edit_roundtrip():
    _setup()
    body = {
        "text": "计算：",
        "items": [{"index": 1, "text": "28+72"}],
        "answer": ["100"],
        "solution": {
            "knowledge": "凑整法",
            "analysis": "个位相加凑十",
            "steps": ["28+72=100"],
            "verification": "100-72=28",
        },
    }
    r = client.put("/api/v1/content/gaosi/301/301-X-01", headers=_ADMIN_HEAD, json=body)
    assert r.status_code == 200, r.text
    assert r.json()["question_id"] == "301-X-01"

    got = client.get("/api/v1/content/gaosi/301", headers=_USER_HEAD)
    assert got.status_code == 200
    assert got.json()["edits"] == [{"question_id": "301-X-01", **body}]

    assert (
        client.delete(
            "/api/v1/content/gaosi/301/301-X-01", headers=_ADMIN_HEAD
        ).status_code
        == 200
    )
    assert client.get("/api/v1/content/gaosi/301", headers=_USER_HEAD).json() == {"edits": []}


def test_gaosi_edit_validation():
    _setup()
    long_answer = {"text": "", "items": [], "answer": ["x" * 1001], "solution": {}}
    assert (
        client.put(
            "/api/v1/content/gaosi/301/q1", headers=_ADMIN_HEAD, json=long_answer
        ).status_code
        == 400
    )
    assert (
        client.put("/api/v1/content/gaosi/301/q1", headers=_USER_HEAD, json={}).status_code
        == 403
    )
    assert client.get("/api/v1/content/gaosi/0", headers=_USER_HEAD).status_code == 400


def _rich_body(html: str, slots: list[dict]) -> dict:
    return {
        "text": "",
        "items": [],
        "answer": [],
        "solution": {"knowledge": "凑整", "analysis": "", "steps": [], "verification": ""},
        "stem": {"html": html, "slots": slots},
    }


def test_gaosi_rich_stem_roundtrip():
    _setup()
    body = _rich_body(
        '<p>计算：<span data-gaosi-slot="s1"></span></p>',
        [{"id": "s1", "kind": "blank", "answers": ["100", "100分"], "options": [], "correct": 0}],
    )
    r = client.put("/api/v1/content/gaosi/301/301-X-01", headers=_ADMIN_HEAD, json=body)
    assert r.status_code == 200, r.text
    assert r.json()["stem"]["slots"][0]["answers"] == ["100", "100分"]

    got = client.get("/api/v1/content/gaosi/301", headers=_USER_HEAD)
    assert got.status_code == 200
    assert got.json()["edits"] == [{"question_id": "301-X-01", **body}]

    choice = _rich_body(
        '<p>哪个更多？<span data-gaosi-slot="a"></span></p>',
        [
            {
                "id": "a",
                "kind": "choice",
                "answers": [],
                "options": ["一样多", "不一样多"],
                "correct": 0,
            }
        ],
    )
    r = client.put("/api/v1/content/gaosi/301/301-X-01", headers=_ADMIN_HEAD, json=choice)
    assert r.status_code == 200, r.text
    assert r.json()["stem"]["slots"][0]["kind"] == "choice"

    assert (
        client.delete("/api/v1/content/gaosi/301/301-X-01", headers=_ADMIN_HEAD).status_code == 200
    )
    assert client.get("/api/v1/content/gaosi/301", headers=_USER_HEAD).json() == {"edits": []}


def test_gaosi_rich_stem_validation():
    _setup()
    bad_script = _rich_body("", [])
    bad_script["stem"] = {
        "html": '<p><script>alert(1)</script><span data-gaosi-slot="s1"></span></p>',
        "slots": [{"id": "s1", "kind": "blank", "answers": ["1"]}],
    }
    cases = [
        _rich_body("<p>无占位</p>", [{"id": "s1", "kind": "blank", "answers": ["1"]}]),
        _rich_body(
            '<p><span data-gaosi-slot="s1"></span></p>',
            [{"id": "s1", "kind": "choice", "options": ["只有一个"], "correct": 0}],
        ),
        _rich_body(
            '<p><span data-gaosi-slot="s1"></span><span data-gaosi-slot="s1"></span></p>',
            [{"id": "s1", "kind": "blank", "answers": ["1"]}],
        ),
        _rich_body(
            '<p><span data-gaosi-slot="s1"></span></p>',
            [{"id": "s1", "kind": "choice", "options": ["甲", "乙"], "correct": 2}],
        ),
        bad_script,
    ]
    for body in cases:
        r = client.put("/api/v1/content/gaosi/301/q-rich", headers=_ADMIN_HEAD, json=body)
        assert r.status_code == 400, r.text


def test_requires_login():
    assert client.get("/api/v1/content/words").status_code == 401
    assert client.get("/api/v1/content/listening/pet").status_code == 401
    assert client.get("/api/v1/content/gaosi/301").status_code == 401
