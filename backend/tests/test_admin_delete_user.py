"""管理后台删除账号：权限守卫、级联清理、其他用户数据不受影响。"""
from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.main import app
from app.models.budget import AiSession, UsageAlert
from app.models.extra import CustomSentence, CustomWord
from app.models.learning import Mastery, Mistake, Plan, Progress
from app.models.speak import (
    SpeakDay,
    SpeakLog,
    SpeakPlan,
    SpeakProfile,
    SpeakReview,
    SpeakTime,
)
from app.models.usage import Usage
from app.models.user import InviteCode, User

client = TestClient(app)

_USER_SCOPED = (
    Mastery,
    Mistake,
    Progress,
    Plan,
    Usage,
    UsageAlert,
    AiSession,
    CustomWord,
    CustomSentence,
    SpeakLog,
    SpeakDay,
    SpeakPlan,
    SpeakTime,
    SpeakProfile,
    SpeakReview,
)


def _claim_admin() -> tuple[str, int]:
    db = SessionLocal()
    db.add(InviteCode(code="INV-BOSS"))
    db.commit()
    db.close()
    r = client.post(
        "/api/v1/auth/claim",
        json={"username": "boss", "password": "pet-test-pass", "invite_code": "INV-BOSS"},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    return body["access_token"], body["user_id"]


def _register(username: str) -> tuple[str, int]:
    db = SessionLocal()
    db.add(InviteCode(code=f"INV-{username}"))
    db.commit()
    db.close()
    r = client.post(
        "/api/v1/auth/register",
        json={
            "username": username,
            "password": "pet-test-pass",
            "invite_code": f"INV-{username}",
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    return body["access_token"], body["user_id"]


def _h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _seed(user_id: int) -> None:
    db = SessionLocal()
    db.add_all(
        [
            Mastery(user_id=user_id, word_id="w1", mastered_dims="meaning"),
            Mistake(user_id=user_id, word_id="w1", dims="spelling"),
            Progress(user_id=user_id, key="pet:t1", seen="[]", idx=1),
            Plan(user_id=user_id, length=7),
            Usage(user_id=user_id, day="2026-11-29", est_cost_milli=10),
            UsageAlert(user_id=user_id, period="total", period_key="all", stage=1),
            AiSession(user_id=user_id, mode="talk"),
            CustomWord(user_id=user_id, word="apple"),
            CustomSentence(user_id=user_id, sid="t2:1:1:hello", en="Hello."),
            SpeakLog(user_id=user_id, mode="shadow"),
            SpeakDay(user_id=user_id, day=1),
            SpeakPlan(user_id=user_id, length=30),
            SpeakTime(user_id=user_id, day="2026-11-29", mode="talk", seconds=30),
            SpeakProfile(user_id=user_id, content="profile"),
            SpeakReview(user_id=user_id, child_said="I go school."),
        ]
    )
    db.commit()
    db.close()


def test_delete_user_cascades_and_keeps_others():
    admin_token, _ = _claim_admin()
    _, kid_id = _register("kid")
    _, other_id = _register("other")
    _seed(kid_id)
    _seed(other_id)

    r = client.delete(f"/api/v1/admin/users/{kid_id}", headers=_h(admin_token))
    assert r.status_code == 200, r.text
    assert r.json() == {"deleted": True, "username": "kid"}

    db = SessionLocal()
    try:
        assert db.get(User, kid_id) is None
        for model in _USER_SCOPED:
            assert db.query(model).filter(model.user_id == kid_id).count() == 0, model.__name__
            assert db.query(model).filter(model.user_id == other_id).count() == 1, model.__name__
        # 邀请码保留已使用状态，标记为原用户已删除
        code = db.query(InviteCode).filter(InviteCode.code == "INV-kid").one()
        assert code.used_by == -1
        assert code.used_at is not None
    finally:
        db.close()


def test_delete_user_guards():
    admin_token, admin_id = _claim_admin()
    kid_token, kid_id = _register("kid")

    # 普通账号无权删除
    assert client.delete(f"/api/v1/admin/users/{kid_id}", headers=_h(kid_token)).status_code == 403

    # 不能删除当前登录账号
    r = client.delete(f"/api/v1/admin/users/{admin_id}", headers=_h(admin_token))
    assert r.status_code == 400
    assert "当前登录" in r.json()["detail"]

    # 不能删除其他管理员账号
    db = SessionLocal()
    other = User(username="boss2", password_hash="x", display_name="boss2", is_admin=True)
    db.add(other)
    db.commit()
    other_id = other.id
    db.close()
    r = client.delete(f"/api/v1/admin/users/{other_id}", headers=_h(admin_token))
    assert r.status_code == 400
    assert "管理员" in r.json()["detail"]

    # 不存在的账号
    assert client.delete("/api/v1/admin/users/99999", headers=_h(admin_token)).status_code == 404
