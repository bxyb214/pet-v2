"""阅读全文人工修订：管理员富文本编辑 + 清洗 + 学生读取。"""
from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.main import app
from app.models.user import InviteCode
from app.services.reading_edit import sanitize_html

client = TestClient(app)

_ADMIN_HEAD: dict[str, str] = {}
_USER_HEAD: dict[str, str] = {}


def _setup() -> None:
    db = SessionLocal()
    db.add(InviteCode(code="R-INVITE"))
    db.commit()
    db.close()
    r = client.post(
        "/api/v1/auth/claim",
        json={"username": "radmin", "password": "pet-test-pass", "invite_code": "R-INVITE"},
    )
    assert r.status_code == 201, r.text
    _ADMIN_HEAD.update({"Authorization": f"Bearer {r.json()['access_token']}"})

    db = SessionLocal()
    db.add(InviteCode(code="R-INVITE-2"))
    db.commit()
    db.close()
    r2 = client.post(
        "/api/v1/auth/register",
        json={"username": "ruser", "password": "pet-test-pass", "invite_code": "R-INVITE-2"},
    )
    assert r2.status_code == 201, r2.text
    _USER_HEAD.update({"Authorization": f"Bearer {r2.json()['access_token']}"})


def test_sanitize_html_keeps_safe_tags():
    raw = (
        '<p onclick="alert(1)">Hi <b>bold</b> <span style="color:red">span</span>'
        '<script>alert(1)</script><img src=x onerror=alert(2)></p><ul><li>one</li></ul>'
    )
    out = sanitize_html(raw)
    assert out == "<p>Hi <b>bold</b> span</p><ul><li>one</li></ul>"


def test_sanitize_html_balances_tags():
    assert sanitize_html("<p><b>a") == "<p><b>a</b></p>"
    assert sanitize_html("a < b & c") == "a &lt; b &amp; c"


def test_admin_put_and_user_get():
    _setup()
    html = '<h3>Title</h3><p>Hello <strong>world</strong>.<script>x</script></p>'
    r = client.put(
        "/api/v1/reading/full/pet/201/2", headers=_ADMIN_HEAD, json={"html": html}
    )
    assert r.status_code == 200, r.text
    assert r.json()["html"] == "<h3>Title</h3><p>Hello <strong>world</strong>.</p>"

    # 学生（非管理员）也能读到覆盖内容，且只返回已覆盖的 Part
    r2 = client.get("/api/v1/reading/full/pet/201", headers=_USER_HEAD)
    assert r2.status_code == 200
    assert r2.json()["parts"] == {"2": "<h3>Title</h3><p>Hello <strong>world</strong>.</p>"}

    assert client.get("/api/v1/reading/full/pet/202", headers=_USER_HEAD).json() == {"parts": {}}


def test_non_admin_cannot_edit():
    _setup()
    r = client.put("/api/v1/reading/full/ket/1/1", headers=_USER_HEAD, json={"html": "<p>x</p>"})
    assert r.status_code == 403
    assert client.delete("/api/v1/reading/full/ket/1/1", headers=_USER_HEAD).status_code == 403


def test_blank_html_resets_and_delete():
    _setup()
    assert (
        client.put(
            "/api/v1/reading/full/ket/101/3", headers=_ADMIN_HEAD, json={"html": "<p>abc</p>"}
        ).status_code
        == 200
    )
    # 清空内容 = 恢复默认
    r = client.put(
        "/api/v1/reading/full/ket/101/3", headers=_ADMIN_HEAD, json={"html": "<p> <br></p>"}
    )
    assert r.status_code == 200
    assert r.json()["html"] == ""
    assert client.get("/api/v1/reading/full/ket/101", headers=_ADMIN_HEAD).json() == {"parts": {}}

    client.put("/api/v1/reading/full/ket/101/4", headers=_ADMIN_HEAD, json={"html": "<p>keep</p>"})
    assert (
        client.delete("/api/v1/reading/full/ket/101/4", headers=_ADMIN_HEAD).status_code == 200
    )
    assert client.get("/api/v1/reading/full/ket/101", headers=_ADMIN_HEAD).json() == {"parts": {}}


def test_invalid_keys():
    _setup()
    assert (
        client.put(
            "/api/v1/reading/full/fce/1/1", headers=_ADMIN_HEAD, json={"html": "<p>x</p>"}
        ).status_code
        == 400
    )
    assert (
        client.put(
            "/api/v1/reading/full/pet/1/7", headers=_ADMIN_HEAD, json={"html": "<p>x</p>"}
        ).status_code
        == 400
    )
    assert client.get("/api/v1/reading/full/pet/0", headers=_ADMIN_HEAD).status_code == 400


def test_requires_login():
    assert client.get("/api/v1/reading/full/pet/201").status_code == 401
