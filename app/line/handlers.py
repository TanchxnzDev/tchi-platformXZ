"""จัดการ event จาก LINE แบ่งเป็น 2 จังหวะ

1. store_events   — บันทึกลง DB "ก่อน" ตอบ LINE ถ้าบันทึกไม่ได้จะตอบ 503 ให้ LINE ส่งมาใหม่ → ข้อความไม่หาย
2. respond_events — ดึงโปรไฟล์/ส่งข้อความตอบ "หลัง" ตอบ 200 แล้ว เพราะช้าและพลาดได้โดยข้อมูลไม่เสีย

แต่ละ event commit แยกกัน → event หนึ่งพัง ไม่ทำให้ event อื่นหาย
"""

import logging
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qs

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_sessionmaker
from app.line.client import LineClient, text_message
from app.line.events import Event
from app.line.messages import NOT_READY_TEXT, register_message, welcome_messages
from app.models import ChatMessage, LineAccount
from app.models.messaging import MessageType, Sender

log = logging.getLogger(__name__)

MESSAGE_TYPES = {t.value for t in MessageType}


def is_supported(event: Event) -> bool:
    if event.mode == "standby":
        return False  # channel อื่นกำลังคุมแชทอยู่
    if not event.source or event.source.type != "user" or not event.source.user_id:
        log.info("ข้าม event จาก %s (รองรับเฉพาะแชท 1:1)", event.source.type if event.source else "?")
        return False
    return True


async def store_events(events: list[Event]) -> tuple[list[Event], bool]:
    """บันทึก event ลง DB คืน (event ที่บันทึกแล้ว, บันทึกครบทุกตัวไหม)"""
    stored: list[Event] = []
    all_ok = True
    async with get_sessionmaker()() as db:
        for event in filter(is_supported, events):
            try:
                await store_event(db, event)
                await db.commit()
                stored.append(event)
            except Exception as exc:
                all_ok = False
                # log แค่ชนิด error: ข้อความเต็มของ SQLAlchemy มีค่าที่บันทึก (ข้อความคนไข้) ติดมาด้วย
                log.error("บันทึก event ไม่สำเร็จ: type=%s id=%s error=%s", event.type, event.webhook_event_id, type(exc).__name__)
                await db.rollback()
    return stored, all_ok


async def store_event(db: AsyncSession, event: Event) -> None:
    account = await get_or_create_account(db, event.source.user_id)
    if event.type == "follow":
        account.is_following = True
    elif event.type == "unfollow":
        account.is_following = False
    elif event.type == "message" and event.message:
        account.is_following = True  # ส่งข้อความได้ = เป็นเพื่อนอยู่
        await save_incoming_message(db, account, event)


async def respond_events(events: list[Event], line: LineClient | None) -> None:
    async with get_sessionmaker()() as db:
        for event in events:
            try:
                await respond_event(db, event, line)
                await db.commit()
            except Exception as exc:
                log.error("ตอบ event ไม่สำเร็จ: type=%s id=%s error=%s", event.type, event.webhook_event_id, type(exc).__name__)
                await db.rollback()


async def respond_event(db: AsyncSession, event: Event, line: LineClient | None) -> None:
    account = await get_or_create_account(db, event.source.user_id)
    if event.type == "follow":
        await fill_profile(account, line)
        await send_reply(db, account, event.reply_token, welcome_messages(), line)
    elif event.type == "message":
        if account.display_name is None:
            await fill_profile(account, line)
    elif event.type == "postback":
        await send_reply(db, account, event.reply_token, [postback_reply(event)], line)
    elif event.type != "unfollow":
        log.info("ยังไม่รองรับ event type=%s", event.type)


def postback_reply(event: Event) -> dict[str, Any]:
    """ปุ่มใน Rich Menu ส่ง data แบบ "action=register" """
    action = parse_qs((event.postback or {}).get("data", "")).get("action", [""])[0]
    return register_message() if action == "register" else text_message(NOT_READY_TEXT)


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
                text=m.get("text") or m.get("altText"),
                payload=None if m.get("type") == "text" else m,
                is_read_by_staff=True,
            )
        )
    if not sent:
        log.info("ไม่ได้ส่งข้อความถึงผู้ใช้ (ไม่มี client หรือ reply token)")
