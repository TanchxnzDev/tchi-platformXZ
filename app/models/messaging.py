"""แชท LINE และข้อความตั้งเวลา"""

import enum
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, SmallInteger, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, str_enum


class Sender(enum.StrEnum):
    PATIENT = "patient"
    AI = "ai"
    STAFF = "staff"
    SYSTEM = "system"  # ข้อความอัตโนมัติ เช่น ต้อนรับ, ข้อความตั้งเวลา


class MessageType(enum.StrEnum):
    TEXT = "text"
    IMAGE = "image"
    STICKER = "sticker"
    FLEX = "flex"
    OTHER = "other"


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        # หน้าแชทดึง "ข้อความล่าสุดของบัญชีนี้" บ่อยที่สุด
        Index("ix_chat_messages_account_created", "line_account_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    line_account_id: Mapped[int] = mapped_column(ForeignKey("line_accounts.id", ondelete="CASCADE"))
    sender: Mapped[Sender] = mapped_column(str_enum(Sender, "sender"))
    staff_id: Mapped[int | None] = mapped_column(ForeignKey("staff_users.id", ondelete="SET NULL"))
    message_type: Mapped[MessageType] = mapped_column(
        str_enum(MessageType, "message_type"), default=MessageType.TEXT, server_default=MessageType.TEXT.value
    )
    text: Mapped[str | None] = mapped_column(Text)
    # path ไฟล์รูปที่ดาวน์โหลดจาก LINE (เก็บนอก web root, เปิดผ่าน endpoint ที่ตรวจสิทธิ์)
    media_path: Mapped[str | None] = mapped_column(String(500))
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)  # เช่น Flex JSON ที่ส่งไป
    # id ข้อความของ LINE — unique กันบันทึกซ้ำเมื่อ LINE ส่ง webhook ซ้ำ (redelivery)
    line_message_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    is_read_by_staff: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ScheduleStatus(enum.StrEnum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ScheduledMessage(TimestampMixin, Base):
    __tablename__ = "scheduled_messages"
    __table_args__ = (
        # worker ค้นหา "ข้อความที่ถึงเวลาและยังไม่ส่ง" ทุกนาที
        Index("ix_scheduled_messages_status_send_at", "status", "send_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    line_account_id: Mapped[int] = mapped_column(ForeignKey("line_accounts.id", ondelete="CASCADE"))
    phase_name: Mapped[str | None] = mapped_column(String(50))
    send_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    message_text: Mapped[str | None] = mapped_column(Text)
    message_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    status: Mapped[ScheduleStatus] = mapped_column(
        str_enum(ScheduleStatus, "schedule_status"),
        default=ScheduleStatus.PENDING,
        server_default=ScheduleStatus.PENDING.value,
    )
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    last_error: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("staff_users.id", ondelete="SET NULL"))
