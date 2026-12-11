"""ทดสอบระบบ login หลังบ้าน (Phase 4) — ใช้ฐาน tchi_test"""

import re
from datetime import timedelta

import pytest
from sqlalchemy import select, text, update

from app.core.db import get_sessionmaker
from app.core.security import hash_password, token_hash
from app.models import AuditLog, StaffSession, StaffUser
from app.models.staff import StaffRole
from app.routers.admin_deps import SESSION_COOKIE
from app.services.auth import utcnow

PASSWORD = "Test-Passw0rd-123"  # ค่าทดสอบ ใช้เฉพาะฐาน tchi_test


async def reset_db():
    async with get_sessionmaker()() as db, db.begin():
        await db.execute(text("TRUNCATE staff_sessions, audit_logs, staff_users RESTART IDENTITY CASCADE"))


async def add_staff(username="nurse", active=True, role=StaffRole.CLINICIAN):
    async with get_sessionmaker()() as db, db.begin():
        db.add(
            StaffUser(
                username=username,
                display_name="พยาบาลทดสอบ",
                password_hash=hash_password(PASSWORD),
                role=role,
                is_active=active,
            )
        )


async def run_sql(fn):
    async with get_sessionmaker()() as db, db.begin():
        return await fn(db)


@pytest.fixture
def client(db_client):
    db_client.portal.call(reset_db)
    db_client.cookies.clear()
    return db_client


def csrf_from(client) -> str:
    html = client.get("/admin/login").text
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def login(client, username="nurse", password=PASSWORD, next_path="/admin"):
    token = csrf_from(client)
    return client.post(
        "/admin/login",
        data={"username": username, "password": password, "csrf_token": token, "next": next_path},
    )


def audit_actions(client) -> list[str]:
    async def q(db):
        return list((await db.execute(select(AuditLog.action).order_by(AuditLog.id))).scalars())

    return client.portal.call(run_sql, q)


# ---------------------------------------------------------------- tests


def test_dashboard_requires_login(client):
    res = client.get("/admin")
    assert res.status_code == 303
    assert res.headers["location"] == "/admin/login?next=/admin"


def test_login_success_sets_secure_cookie(client):
    client.portal.call(add_staff)
    res = login(client)
    assert res.status_code == 303 and res.headers["location"] == "/admin"
    cookie = res.headers["set-cookie"]
    assert SESSION_COOKIE in cookie and "HttpOnly" in cookie and "Secure" in cookie and "Path=/admin" in cookie

    page = client.get("/admin")
    assert page.status_code == 200
    assert "พยาบาลทดสอบ" in page.text
    assert page.headers["cache-control"] == "no-store"
    assert audit_actions(client) == ["login_success"]


def test_session_token_is_stored_hashed(client):
    client.portal.call(add_staff)
    login(client)
    raw = client.cookies.get(SESSION_COOKIE)

    async def q(db):
        return (await db.execute(select(StaffSession.token_hash))).scalar_one()

    stored = client.portal.call(run_sql, q)
    assert stored != raw and stored == token_hash(raw)


def test_wrong_password_and_unknown_user_get_same_message(client):
    client.portal.call(add_staff)
    wrong = login(client, password="nope")
    unknown = login(client, username="ghost")
    for res in (wrong, unknown):
        assert res.status_code == 401
        assert "ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง" in res.text
    assert audit_actions(client) == ["login_failed", "login_failed"]


def test_login_without_csrf_is_rejected(client):
    client.portal.call(add_staff)
    client.get("/admin/login")
    res = client.post("/admin/login", data={"username": "nurse", "password": PASSWORD, "csrf_token": "forged"})
    assert res.status_code == 400


def test_account_locks_after_repeated_failures(client):
    client.portal.call(add_staff)
    for _ in range(5):
        login(client, password="wrong")
    res = login(client)  # รหัสถูก แต่ถูกล็อกแล้ว
    assert res.status_code == 401
    assert "บัญชีถูกล็อกชั่วคราว" in res.text
    assert "account_locked" in audit_actions(client)


def test_inactive_account_cannot_login(client):
    client.portal.call(add_staff, "former", False)
    res = login(client, username="former")
    assert res.status_code == 401


def test_logout_revokes_session(client):
    client.portal.call(add_staff)
    login(client)
    old_cookie = client.cookies.get(SESSION_COOKIE)
    html = client.get("/admin").text
    token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
    res = client.post("/admin/logout", data={"csrf_token": token})
    assert res.status_code == 303

    client.cookies.set(SESSION_COOKIE, old_cookie, path="/admin")  # ลองใช้ cookie เก่า
    assert client.get("/admin").status_code == 303
    assert audit_actions(client)[-1] == "logout"


def test_idle_session_expires(client):
    client.portal.call(add_staff)
    login(client)

    async def make_idle(db):
        await db.execute(update(StaffSession).values(last_seen_at=utcnow() - timedelta(hours=1)))

    client.portal.call(run_sql, make_idle)
    assert client.get("/admin").status_code == 303


def test_next_parameter_cannot_redirect_offsite(client):
    client.portal.call(add_staff)
    res = login(client, next_path="https://evil.example.com/")
    assert res.headers["location"] == "/admin"
