"""ตัดสินใจว่าจะทำอะไรกับข้อความของคนไข้ — ด่านความปลอดภัยทำงานก่อนถึง AI เสมอ

ลำดับ: อาการฉุกเฉิน → คำสั่ง (เจ้าหน้าที่/น้องฟ้า/ปรึกษา) → เจ้าหน้าที่รับช่วงอยู่? → เรื่องยา → ส่งเข้าคิว AI
"""

import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai import prompts, red_flags, safety
from app.core.config import get_settings
from app.line.client import text_message
from app.models import ChatMessage, LineAccount
from app.models.messaging import Sender
from app.models.patient import ChatMode
from app.services import ai_jobs

Messages = list[dict[str, Any]]

HUMAN_WORDS = {"เจ้าหน้าที่", "คุยกับเจ้าหน้าที่", "ติดต่อเจ้าหน้าที่", "ขอคุยกับเจ้าหน้าที่", "คุยกับคน", "ขอคุยกับคน"}
INTAKE_WORDS = {"ปรึกษา", "ปรึกษาอาการ", "ปรึกษาน้องฟ้า", "ซักประวัติ", "ซักอาการ"}


async def on_message(
    db: AsyncSession, account: LineAccount, message_type: str, content: str, reply_token: str | None
) -> tuple[Messages, bool]:
    """คืน (ข้อความคงที่ที่ต้องตอบทันที, ส่งเข้าคิว AI แล้วหรือไม่)"""
    if not get_settings().ai_chat_enabled_for(account.id):
        return [], False
    if message_type != "text":
        quiet = message_type == "sticker" or account.chat_mode == ChatMode.HUMAN
        return ([] if quiet else [text_message(prompts.MEDIA_TEXT)]), False

    asked = await last_bot_text(db, account.id)
    after_danger_question = asked in (prompts.DANGER_QUESTION, prompts.DANGER_FOLLOWUP)
    hit = red_flags.detect(content, await recent_patient_texts(db, account.id))
    if not hit and after_danger_question:
        hit = red_flags.detect_answer(content)
    if hit:
        await ai_jobs.cancel_chat(db, account.id)
        if account.chat_mode == ChatMode.INTAKE:
            await ai_jobs.close_intake(db, account)  # ไม่ถามต่อ ให้โทร 1669 อย่างเดียว
        return [emergency_message(hit, content)], False

    command = re.sub(r"\s|ค่ะ|คะ|ครับ", "", content)
    if command in HUMAN_WORDS:
        account.chat_mode = ChatMode.HUMAN
        await ai_jobs.cancel_chat(db, account.id)
        return [text_message(prompts.HUMAN_TEXT)], False
    if command in INTAKE_WORDS:
        return await start_intake(db, account), False
    if account.chat_mode == ChatMode.HUMAN:
        if command != "น้องฟ้า":
            return [], False
        account.chat_mode = ChatMode.GENERAL
        return [text_message(prompts.BACK_TEXT)], False

    if safety.is_medication_question(content):
        await ai_jobs.cancel_chat(db, account.id)
        messages = [text_message(prompts.MEDICATION_TEXT)]
        if account.chat_mode == ChatMode.INTAKE and asked:
            # ถามคำถามเดิมซ้ำ ไม่อย่างนั้นการซักอาการค้างเพราะคนไข้ไม่รู้ว่าต้องตอบอะไรต่อ
            messages.append(text_message(asked.split("\n\n")[-1]))
        return messages, False

    if account.chat_mode == ChatMode.INTAKE and asked in prompts.INTAKE_QUESTIONS.values() and safety.is_bare_yes(content):
        detail = prompts.DANGER_FOLLOWUP if asked == prompts.DANGER_QUESTION else prompts.DETAIL_FOLLOWUP
        return [text_message(detail)], False

    if not ai_jobs.worker_online() or await ai_jobs.over_daily_limit(db, account.id):
        if await ai_jobs.recently_sent(db, account.id, prompts.FALLBACK_TEXT, ai_jobs.FALLBACK_EVERY):
            return [], False
        return [text_message(prompts.FALLBACK_TEXT)], False

    await ai_jobs.enqueue_chat(db, account.id, reply_token)
    return [], True


async def start_intake(db: AsyncSession, account: LineAccount) -> Messages:
    await ai_jobs.cancel_chat(db, account.id)
    account.chat_mode = ChatMode.INTAKE
    return [text_message(prompts.INTAKE_OPENING)]


async def recent_patient_texts(db: AsyncSession, account_id: int) -> list[str]:
    """ข้อความก่อนหน้า (ไม่รวมล่าสุด) — บางอาการฉุกเฉินต้องดูร่วมกันหลายข้อความ"""
    stmt = (
        select(ChatMessage.text)
        .where(
            ChatMessage.line_account_id == account_id,
            ChatMessage.sender == Sender.PATIENT,
            ChatMessage.text.is_not(None),
            ChatMessage.created_at > ai_jobs.utcnow() - ai_jobs.HISTORY_WINDOW,
        )
        .order_by(ChatMessage.id.desc())
        .limit(red_flags.RECENT_MESSAGE_LIMIT + 1)
    )
    return list(reversed((await db.execute(stmt)).scalars().all()[1:]))


async def last_bot_text(db: AsyncSession, account_id: int) -> str | None:
    stmt = (
        select(ChatMessage.text)
        .where(ChatMessage.line_account_id == account_id, ChatMessage.sender.in_((Sender.AI, Sender.SYSTEM)))
        .order_by(ChatMessage.id.desc())
        .limit(1)
    )
    return (await db.execute(stmt)).scalar_one_or_none()


def emergency_texts() -> list[str]:
    """ข้อความฉุกเฉินทุกแบบ — หน้าเจ้าหน้าที่ใช้หาว่าแชทไหนเพิ่งมีเหตุฉุกเฉิน"""
    return [
        red_flags.message(red_flags.RedFlagHit(rule, (), (rule.rule_id,)), language=language)
        for rule in red_flags.RULES
        for language in ("th", "en")
    ]


def emergency_message(hit: red_flags.RedFlagHit, content: str) -> dict[str, Any]:
    call = {"type": "action", "action": {"type": "uri", "label": "โทร 1669", "uri": "tel:1669"}}
    message = text_message(red_flags.message(hit, language=red_flags.reply_language(content)))
    return {**message, "quickReply": {"items": [call]}}
