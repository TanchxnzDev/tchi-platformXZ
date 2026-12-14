"""ข้อมูลสำหรับกล่องแชทของเจ้าหน้าที่ (อ่านอย่างเดียว + ทำเครื่องหมายว่าอ่านแล้ว)"""

from dataclasses import dataclass
from typing import Any

from sqlalchemy import case, exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.ai import prompts
from app.models import AiJob, ChatMessage, LineAccount, Patient
from app.models.ai_job import AiJobKind, AiJobStatus
from app.models.messaging import Sender
from app.models.patient import ChatMode
from app.services.chat import emergency_texts

LIST_LIMIT = 100
MESSAGE_LIMIT = 200
SUMMARY_LIMIT = 5


@dataclass
class ChatRow:
    account: LineAccount
    name: str
    unread: int
    emergency: bool
    wants_human: bool
    last_at: Any


def account_name(account: LineAccount, patient: Patient | None) -> str:
    if patient:
        return f"{patient.first_name} {patient.last_name}"
    return account.display_name or f"บัญชี LINE #{account.id}"


async def list_chats(db: AsyncSession) -> list[ChatRow]:
    """เรียง: มีเหตุฉุกเฉินที่ยังไม่อ่าน → ขอคุยกับเจ้าหน้าที่และยังไม่อ่าน → ยังไม่อ่าน → ล่าสุด"""
    is_unread = (ChatMessage.sender == Sender.PATIENT) & ChatMessage.is_read_by_staff.is_(False)
    stats = (
        select(
            ChatMessage.line_account_id.label("account_id"),
            func.max(ChatMessage.created_at).label("last_at"),
            func.count().filter(is_unread).label("unread"),
            func.min(ChatMessage.id).filter(is_unread).label("first_unread"),
        )
        .group_by(ChatMessage.line_account_id)
        .subquery()
    )
    warning = aliased(ChatMessage)
    emergency = exists().where(
        warning.line_account_id == LineAccount.id,
        warning.sender == Sender.SYSTEM,
        warning.id > stats.c.first_unread,
        warning.text.in_(emergency_texts()),
    )
    human = (LineAccount.chat_mode == ChatMode.HUMAN) & (stats.c.unread > 0)
    stmt = (
        select(LineAccount, Patient, stats.c.unread, stats.c.last_at, emergency.label("emergency"))
        .join(stats, stats.c.account_id == LineAccount.id)
        .outerjoin(Patient, Patient.id == LineAccount.patient_id)
        .order_by(case((emergency, 0), (human, 1), (stats.c.unread > 0, 2), else_=3), stats.c.last_at.desc())
        .limit(LIST_LIMIT)
    )
    return [
        ChatRow(account, account_name(account, patient), unread, bool(urgent), account.chat_mode == ChatMode.HUMAN, last_at)
        for account, patient, unread, last_at, urgent in (await db.execute(stmt)).all()
    ]


async def recent_messages(db: AsyncSession, account_id: int) -> list[ChatMessage]:
    stmt = (
        select(ChatMessage)
        .where(ChatMessage.line_account_id == account_id)
        .order_by(ChatMessage.id.desc())
        .limit(MESSAGE_LIMIT)
    )
    return list(reversed((await db.execute(stmt)).scalars().all()))


async def recent_summaries(db: AsyncSession, account_id: int) -> list[dict[str, Any]]:
    stmt = (
        select(AiJob)
        .where(
            AiJob.line_account_id == account_id,
            AiJob.kind == AiJobKind.INTAKE_SUMMARY,
            AiJob.status == AiJobStatus.DONE,
        )
        .order_by(AiJob.id.desc())
        .limit(SUMMARY_LIMIT)
    )
    out = []
    for job in (await db.execute(stmt)).scalars():
        summary = (job.result or {}).get("summary") or {}
        # สรุปรุ่นเก่ามีหัวข้อน้อยกว่า → แสดงเฉพาะหัวข้อที่มี
        out.append({"at": job.created_at, "rows": [(label, summary[k]) for k, label in prompts.SUMMARY_FIELDS.items() if k in summary]})
    return out


async def mark_read(db: AsyncSession, account_id: int, up_to_id: int) -> None:
    """เฉพาะข้อความที่เจ้าหน้าที่เห็นบนหน้าจอ ข้อความที่เข้ามาหลังจากนั้นยังเป็น "ยังไม่อ่าน" """
    await db.execute(
        update(ChatMessage)
        .where(
            ChatMessage.line_account_id == account_id,
            ChatMessage.id <= up_to_id,
            ChatMessage.is_read_by_staff.is_(False),
        )
        .values(is_read_by_staff=True)
    )
