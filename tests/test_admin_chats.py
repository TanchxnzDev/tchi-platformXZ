"""กล่องแชทของเจ้าหน้าที่"""

import re

import pytest
from sqlalchemy import select, text

from app.ai import red_flags
from app.models import AiJob, AuditLog, ChatMessage, LineAccount
from app.models.ai_job import AiJobKind, AiJobStatus
from app.models.messaging import Sender
from app.models.patient import ChatMode
from app.models.staff import StaffRole
from tests.test_admin_auth import add_staff, login, run_sql
from tests.test_admin_auth import reset_db as reset_staff


async def seed(db):
    await db.execute(text("TRUNCATE chat_messages, line_accounts, patients, ai_jobs RESTART IDENTITY CASCADE"))
    db.add_all(
        [
            LineAccount(line_user_id="U1", display_name="คนทั่วไป"),
            LineAccount(line_user_id="U2", display_name="คนฉุกเฉิน"),
            LineAccount(line_user_id="U3", display_name="ขอเจ้าหน้าที่", chat_mode=ChatMode.HUMAN),
        ]
    )
    await db.flush()
    warning = red_flags.message(red_flags.detect("แน่นหน้าอก"))
    for account, sender, content in [
        (2, Sender.PATIENT, "แน่นหน้าอก"),
        (2, Sender.SYSTEM, warning),
        (3, Sender.PATIENT, "ขอคุยกับคน"),
        (1, Sender.PATIENT, "<script>alert(1)</script>"),
        (1, Sender.PATIENT, "ปวดเข่า"),
    ]:
        db.add(ChatMessage(line_account_id=account, sender=sender, text=content, is_read_by_staff=sender != Sender.PATIENT))
        await db.flush()
    db.add(
        AiJob(
            line_account_id=1, kind=AiJobKind.INTAKE_SUMMARY, status=AiJobStatus.DONE,
            result={"summary": {"chief_complaint": "ปวดเข่าขวา"}},
        )
    )


@pytest.fixture
def client(db_client):
    db_client.portal.call(reset_staff)
    db_client.portal.call(run_sql, seed)
    db_client.cookies.clear()
    return db_client


def sign_in(client, role=StaffRole.CLINICIAN):
    client.portal.call(add_staff, "nurse", True, role)
    assert login(client).status_code == 303


def read_flags(client, account_id):
    async def q(db):
        stmt = select(ChatMessage.is_read_by_staff).where(ChatMessage.line_account_id == account_id).order_by(ChatMessage.id)
        return list((await db.execute(stmt)).scalars())

    return client.portal.call(run_sql, q)


def test_requires_login(client):
    for path in ("/admin/chats", "/admin/chats/1"):
        assert client.get(path).headers["location"].startswith("/admin/login")
    assert client.post("/admin/chats/1/read", data={"up_to_id": 9}).status_code == 303


def test_urgent_chats_come_first(client):
    sign_in(client)
    html = client.get("/admin/chats").text
    assert html.index("คนฉุกเฉิน") < html.index("ขอเจ้าหน้าที่") < html.index("คนทั่วไป")
    assert html.count("อาการฉุกเฉิน") == 1
    assert "4 ยังไม่อ่าน" in client.get("/admin").text


def test_detail_shows_summary_escapes_text_and_is_audited(client):
    sign_in(client)
    page = client.get("/admin/chats/1")
    assert "ปวดเข่าขวา" in page.text and "&lt;script&gt;alert(1)" in page.text
    assert page.headers["cache-control"] == "no-store"
    assert client.get("/admin/chats/99").status_code == 404

    async def q(db):
        return (await db.execute(select(AuditLog).where(AuditLog.action == "view_chat"))).scalars().all()

    [entry] = client.portal.call(run_sql, q)
    assert (entry.target_type, entry.target_id, entry.actor_id) == ("line_account", 1, 1)


def test_mark_read_only_covers_what_was_on_screen(client):
    sign_in(client)
    html = client.get("/admin/chats/1").text
    token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
    assert client.post("/admin/chats/1/read", data={"up_to_id": 4, "csrf_token": "x"}).status_code == 400
    assert client.post("/admin/chats/1/read", data={"up_to_id": 4, "csrf_token": token}).status_code == 303
    assert read_flags(client, 1) == [True, False]
    assert read_flags(client, 3) == [False]


def test_viewer_cannot_mark_read(client):
    sign_in(client, StaffRole.VIEWER)
    html = client.get("/admin/chats/1").text
    assert "/admin/chats/1/read" not in html
    token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
    assert client.post("/admin/chats/1/read", data={"up_to_id": 5, "csrf_token": token}).status_code == 403
