"""ส่งข้อความหาคนไข้ + บันทึกลงประวัติแชท (ทุกข้อความที่ระบบส่งต้องผ่านที่นี่)"""

import logging
from collections.abc import Awaitable
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.line.client import LineClient
from app.models import ChatMessage, LineAccount
from app.models.messaging import MessageType, Sender

log = logging.getLogger(__name__)

# LINE ให้ใช้ reply token ภายในประมาณ 1 นาที — เผื่อเวลาไว้
REPLY_TOKEN_LIFETIME = timedelta(seconds=50)


async def send(
    db: AsyncSession,
    account: LineAccount,
    messages: list[dict[str, Any]],
    line: LineClient | None,
    *,
    reply_token: str | None = None,
    reply_token_at: datetime | None = None,
    last_sender: Sender = Sender.SYSTEM,
    allow_push: bool = False,
) -> bool:
    """ตอบด้วย reply token ก่อน (ฟรี) ถ้าใช้ไม่ได้และ allow_push จึงใช้ push (นับโควตา OA)

    ส่งไม่สำเร็จก็ยังบันทึกประวัติ เพื่อไม่ให้ข้อมูลส่วนอื่นใน transaction หาย
    last_sender: ส่งรวมหลายข้อความได้ แต่ข้อความของ AI คือข้อความสุดท้ายเท่านั้น
    """
    if not messages:
        return False
    sent = False
    token_fresh = reply_token_at is None or datetime.now(UTC) - reply_token_at < REPLY_TOKEN_LIFETIME
    if line is not None and reply_token and token_fresh:
        sent = await _try(line.reply(reply_token, messages), "reply")
    if line is not None and not sent and allow_push:
        sent = await _try(line.push(account.line_user_id, messages), "push")
    for i, m in enumerate(messages):
        is_text = m.get("type") == "text"
        db.add(
            ChatMessage(
                line_account_id=account.id,
                sender=last_sender if i == len(messages) - 1 else Sender.SYSTEM,
                message_type=MessageType.TEXT if is_text else MessageType.FLEX,
                text=m.get("text") or m.get("altText"),
                payload=None if is_text else m,
                is_read_by_staff=True,
            )
        )
    await db.flush()
    if not sent:
        log.warning("ข้อความไม่ถึงผู้ใช้ (ไม่มี client, token หมดอายุ หรือ LINE ปฏิเสธ)")
    return sent


async def _try(call: Awaitable[Any], how: str) -> bool:
    try:
        await call
        return True
    except Exception as exc:
        log.warning("ส่งข้อความแบบ %s ไม่สำเร็จ: %s", how, exc)
        return False
