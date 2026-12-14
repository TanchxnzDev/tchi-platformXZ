"""ทดสอบ LINE webhook (Phase 5) — payload สมมุติ เซ็นด้วย secret ทดสอบ, ใช้ LINE client ปลอม"""

import base64
import hashlib
import hmac
import json

import pytest
from sqlalchemy import select, text

from app.core.db import get_sessionmaker
from app.line.client import verify_signature
from app.main import app
from app.models import ChatMessage, LineAccount
from app.routers.line_webhook import optional_line_client

SECRET = "test-channel-secret"
USER = "U" + "a" * 32


class FakeLine:
    def __init__(self, fail_reply: bool = False):
        self.replies: list[tuple[str, list]] = []
        self.fail_reply = fail_reply

    async def reply(self, token, messages):
        if self.fail_reply:
            raise RuntimeError("LINE down")
        self.replies.append((token, messages))
        return {}

    async def get_profile(self, user_id):
        return {"displayName": "คุณทดสอบ", "pictureUrl": "https://example.com/p.jpg"}


def sign(body: bytes) -> str:
    return base64.b64encode(hmac.new(SECRET.encode(), body, hashlib.sha256).digest()).decode()


def event(type_: str, **kw) -> dict:
    return {
        "type": type_,
        "mode": "active",
        "timestamp": 1796900000000,
        "source": kw.pop("source", {"type": "user", "userId": USER}),
        "webhookEventId": "01TEST",
        "deliveryContext": {"isRedelivery": False},
        **kw,
    }


def post(client, events: list[dict], signature: str | None = "auto"):
    body = json.dumps({"destination": "Ubot", "events": events}).encode()
    headers = {"Content-Type": "application/json"}
    if signature == "auto":
        headers["X-Line-Signature"] = sign(body)
    elif signature:
        headers["X-Line-Signature"] = signature
    return client.post("/line/webhook", content=body, headers=headers)


async def reset_db():
    async with get_sessionmaker()() as db, db.begin():
        await db.execute(text("TRUNCATE chat_messages, line_accounts RESTART IDENTITY CASCADE"))


async def fetch(stmt):
    async with get_sessionmaker()() as db:
        return list((await db.execute(stmt)).scalars())


@pytest.fixture
def fake_line():
    return FakeLine()


@pytest.fixture
def client(db_client, fake_line):
    db_client.portal.call(reset_db)
    app.dependency_overrides[optional_line_client] = lambda: fake_line
    yield db_client
    app.dependency_overrides.pop(optional_line_client, None)


def accounts(client):
    return client.portal.call(fetch, select(LineAccount))


def messages(client):
    return client.portal.call(fetch, select(ChatMessage).order_by(ChatMessage.id))


# ---------------------------------------------------------------- signature


def test_verify_signature_unit():
    body = b'{"events":[]}'
    assert verify_signature(body, sign(body), SECRET)
    assert not verify_signature(body, sign(b"other"), SECRET)
    assert not verify_signature(body, None, SECRET)


def test_rejects_bad_or_missing_signature(client):
    assert post(client, [event("follow", replyToken="r1")], signature="forged").status_code == 400
    assert post(client, [event("follow", replyToken="r1")], signature=None).status_code == 400
    assert accounts(client) == []


def test_console_verify_request_returns_ok(client):
    assert post(client, []).status_code == 200


# ---------------------------------------------------------------- events


def test_follow_creates_account_and_sends_welcome(client, fake_line):
    res = post(client, [event("follow", replyToken="reply-1")])
    assert res.status_code == 200

    [acc] = accounts(client)
    assert acc.line_user_id == USER and acc.is_following
    assert acc.display_name == "คุณทดสอบ"
    assert fake_line.replies[0][0] == "reply-1"
    assert "น้องฟ้า" in fake_line.replies[0][1][0]["text"]
    welcome, button = messages(client)
    assert welcome.sender.value == button.sender.value == "system"
    assert button.payload["template"]["actions"][0]["uri"] == "https://liff.line.me/1234567890-testtest"


def test_text_message_saved_once_even_if_redelivered(client):
    msg = event("message", replyToken="r", message={"id": "m-100", "type": "text", "text": "ปวดท้องค่ะ"})
    post(client, [msg])
    post(client, [msg])  # LINE ส่งซ้ำ
    [m] = messages(client)
    assert (m.sender.value, m.text, m.line_message_id) == ("patient", "ปวดท้องค่ะ", "m-100")
    assert accounts(client)[0].last_message_at is not None


def test_sticker_message_keeps_metadata(client):
    post(client, [event("message", message={"id": "m-200", "type": "sticker", "packageId": "1", "stickerId": "2"})])
    [m] = messages(client)
    assert m.message_type.value == "sticker" and m.text is None
    assert m.payload["stickerId"] == "2"


def test_unfollow_marks_account(client):
    post(client, [event("follow", replyToken="r")])
    post(client, [event("unfollow")])
    assert accounts(client)[0].is_following is False


def test_group_events_are_ignored(client):
    post(client, [event("join", source={"type": "group", "groupId": "C123"}, replyToken="r")])
    assert accounts(client) == []


def test_reply_failure_does_not_lose_data(client, fake_line):
    fake_line.fail_reply = True
    post(client, [event("follow", replyToken="r")])
    assert len(accounts(client)) == 1
    assert len(messages(client)) == 2  # ข้อความต้อนรับยังถูกบันทึกในประวัติ


def test_db_failure_asks_line_to_resend(client, fake_line, monkeypatch):
    """บันทึกไม่ได้ → ต้องไม่ตอบ 200 ไม่งั้น LINE ถือว่าส่งแล้วและข้อความหาย"""

    async def broken(*args):
        raise RuntimeError("db down")

    msg = event("message", replyToken="r", message={"id": "m-300", "type": "text", "text": "ปวดหัวค่ะ"})
    with monkeypatch.context() as m:
        m.setattr("app.line.handlers.save_incoming_message", broken)
        assert post(client, [event("follow", replyToken="f"), msg]).status_code == 503
    assert messages(client) == [] and fake_line.replies == []

    assert post(client, [msg]).status_code == 200  # LINE ส่งซ้ำ → ได้ข้อความครบ
    assert [m.text for m in messages(client)] == ["ปวดหัวค่ะ"]


def test_rich_menu_buttons_always_get_an_answer(client, fake_line):
    post(client, [event("postback", replyToken="r1", postback={"data": "action=register"})])
    post(client, [event("postback", replyToken="r2", postback={"data": "action=my_result"})])
    assert fake_line.replies[0][1][0]["type"] == "template"
    assert "กำลังเตรียม" in fake_line.replies[1][1][0]["text"]
