"""จัดการ event จาก LINE: บันทึกบัญชี + แชทลง DB และส่งข้อความต้อนรับ

ทำงานหลังตอบ 200 ให้ LINE แล้ว (BackgroundTasks) เพราะ LINE ต้องการคำตอบเร็ว
แต่ละ event commit แยกกัน → event หนึ่งพัง ไม่ทำให้ event อื่นหาย
"""

import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_sessionmaker
from app.line.client import LineClient, text_message
from app.line.events import Event
from app.line.messages import WELCOME_TEXT
from app.models import ChatMessage, LineAccount
from app.models.messaging import MessageType, Sender

log = logging.getLogger(__name__)

MESSAGE_TYPES = {t.value for t in MessageType}


async def process_events(events: list[Event], line: LineClient | None) -> None:
    async with get_sessionmaker()() as db:
        for event in events:
            try:
                await handle_event(db, event, line)
                await db.commit()
            except Exception:
                await db.rollback()
                # ไม่ log เนื้อหาข้อความ (ข้อมูลส่วนตัว) — log แค่ชนิดและ id ของ event
                log.exception("จัดการ event ไม่สำเร็จ: type=%s id=%s", event.type, event.webhook_event_id)


async def handle_event(db: AsyncSession, event: Event, line: LineClient | None) -> None:
    if event.mode == "standby":
        return  # channel อื่นกำลังคุมแชทอยู่
    if not event.source or event.source.type != "user" or not event.source.user_id:
        log.info("ข้าม event จาก %s (รองรับเฉพาะแชท 1:1)", event.source.type if event.source else "?")
        return

    account = await get_or_create_account(db, event.source.user_id)

    if event.type == "follow":
        account.is_following = True
        await fill_profile(account, line)
        await send_reply(db, account, event.reply_token, [text_message(WELCOME_TEXT)], line)
    elif event.type == "unfollow":
        account.is_following = False
    elif event.type == "message" and event.message:
        await save_incoming_message(db, account, event)
        if account.display_name is None:
            await fill_profile(account, line)
    else:
        log.info("ยังไม่รองรับ event type=%s", event.type)


async def get_or_create_account(db: AsyncSession, line_user_id: str) -> LineAccount:
    # INSERT ... ON CONFLICT DO NOTHING กันกรณี 2 event มาพร้อมกันแล้วสร้างซ้ำ
    await db.execute(insert(LineAccount).values(line_user_id=line_user_id).on_conflict_do_nothing())
    return (await db.execute(select(LineAccount).where(LineAccount.line_user_id == line_user_id))).scalar_one()


async def save_incoming_message(db: AsyncSession, account: LineAccount, event: Event) -> None:
    msg = event.message
    assert msg is not None
    extra: dict[str, Any] = msg.model_extra or {}
    msg_type = msg.type if msg.type in MESSAGE_TYPES else MessageType.OTHER.value
    payload = None
    if msg.type != "text":
        payload = {"line_type": msg.type, **{k: v for k, v in extra.items() if k not in {"quoteToken"}}}

    # line_message_id unique + DO NOTHING → LINE ส่ง event ซ้ำ (redelivery) ก็ไม่บันทึกซ้ำ
    await db.execute(
        insert(ChatMessage)
        .values(
            line_account_id=account.id,
            sender=Sender.PATIENT,
            message_type=msg_type,
            text=msg.text,
            payload=payload,
            line_message_id=msg.id,
        )
        .on_conflict_do_nothing(index_elements=[ChatMessage.line_message_id])
    )
    account.last_message_at = datetime.now(UTC)


async def fill_profile(account: LineAccount, line: LineClient | None) -> None:
    if line is None:
        return
    try:
        profile = await line.get_profile(account.line_user_id)
    except Exception:
        log.warning("ดึงโปรไฟล์ LINE ไม่สำเร็จ", exc_info=True)
        return
    if profile:
        account.display_name = (profile.get("displayName") or "")[:255] or None
        account.picture_url = (profile.get("pictureUrl") or "")[:1024] or None


async def send_reply(
    db: AsyncSession,
    account: LineAccount,
    reply_token: str | None,
    messages: list[dict[str, Any]],
    line: LineClient | None,
) -> None:
    """ส่งข้อความตอบ + บันทึกลงประวัติแชท (ส่งไม่สำเร็จก็ยังบันทึก DB ส่วนอื่นได้)"""
    sent = False
    if line is not None and reply_token:
        try:
            await line.reply(reply_token, messages)
            sent = True
        except Exception:
            log.warning("ส่งข้อความตอบไม่สำเร็จ", exc_info=True)
    for m in messages:
        db.add(
            ChatMessage(
                line_account_id=account.id,
                sender=Sender.SYSTEM,
                message_type=MessageType.TEXT if m.get("type") == "text" else MessageType.FLEX,
                text=m.get("text"),
                payload=None if m.get("type") == "text" else m,
                is_read_by_staff=True,
            )
        )
    if not sent:
        log.info("ไม่ได้ส่งข้อความถึงผู้ใช้ (ไม่มี client หรือ reply token)")
