"""คิวงาน AI: เว็บบน VPS สร้างงาน → worker บนเครื่อง AI ในคลินิกมาหยิบ → ส่งคำตอบกลับ

ไม่เก็บบทสนทนาซ้ำในตารางนี้ — อ่านจาก chat_messages ตอน worker มาหยิบงาน
"""

import enum
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, SmallInteger, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, str_enum


class AiJobKind(enum.StrEnum):
    CHAT = "chat"                      # ตอบแชท
    INTAKE_SUMMARY = "intake_summary"  # สรุปการซักอาการให้เจ้าหน้าที่ (ไม่ส่งให้คนไข้)


class AiJobStatus(enum.StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"  # มีข้อความใหม่กว่า / เจ้าหน้าที่รับช่วง / เจออาการฉุกเฉิน


class AiJob(Base):
    __tablename__ = "ai_jobs"
    __table_args__ = (
        Index("ix_ai_jobs_status_created", "status", "created_at"),
        # พิมพ์รัว ๆ หลายข้อความ → มีงานรอแค่งานเดียวต่อบัญชี แล้วตอบรวมทีเดียว
        Index(
            "uq_ai_jobs_pending_account_kind",
            "line_account_id",
            "kind",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    line_account_id: Mapped[int] = mapped_column(ForeignKey("line_accounts.id", ondelete="CASCADE"), index=True)
    kind: Mapped[AiJobKind] = mapped_column(str_enum(AiJobKind, "ai_job_kind"))
    status: Mapped[AiJobStatus] = mapped_column(
        str_enum(AiJobStatus, "ai_job_status"), default=AiJobStatus.PENDING, server_default=AiJobStatus.PENDING.value
    )
    # อ่านบทสนทนาถึงข้อความนี้ (chat_messages.id) — ใช้กับงานสรุป
    until_message_id: Mapped[int | None] = mapped_column(BigInteger)
    # ใช้ตอบฟรีได้ครั้งเดียวในเวลาสั้น ๆ ล้างทิ้งเมื่อจบงาน
    reply_token: Mapped[str | None] = mapped_column(String(255))
    reply_token_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    worker_id: Mapped[str | None] = mapped_column(String(64))
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
