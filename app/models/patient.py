"""คนไข้ + บัญชี LINE + ข้อมูลซักประวัติ

ออกแบบให้ "บัญชี LINE" แยกจาก "คนไข้":
- คนเพิ่มเพื่อนแล้วคุยได้เลย แม้ยังไม่ลงทะเบียน → มีแถวใน line_accounts โดย patient_id ยังว่าง
- ลงทะเบียนเสร็จ → ผูก line_accounts.patient_id กับ patients.id
"""

import enum
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    LargeBinary,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, str_enum


class Sex(enum.StrEnum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"


class ChatMode(enum.StrEnum):
    GENERAL = "general"  # คุยทั่วไป
    INTAKE = "intake"    # กำลังซักประวัติ (แทน assessment_pending เดิม)
    HUMAN = "human"      # แอดมินรับช่วงตอบเอง AI หยุดตอบ


class Patient(TimestampMixin, Base):
    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)

    # เลขบัตรประชาชน: เก็บแบบเข้ารหัส (ถอดกลับได้ด้วย key ใน .env) + HMAC สำหรับค้นหา/กันซ้ำ
    # เลขบัตรมีแค่ 13 หลัก → hash ธรรมดาเดาย้อนได้ จึงต้องเป็น HMAC ที่มี secret key
    citizen_id_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    citizen_id_hmac: Mapped[str | None] = mapped_column(String(64), unique=True)

    prefix: Mapped[str | None] = mapped_column(String(30))
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    sex: Mapped[Sex | None] = mapped_column(str_enum(Sex, "sex"))
    birth_date: Mapped[date | None] = mapped_column(Date)
    phone: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(255))
    weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    height_cm: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))

    # ข้อมูลเพิ่มเติมจากฟอร์มที่อาจเปลี่ยนบ่อย (ที่อยู่, อาชีพ, สาขา ฯลฯ)
    extra: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")

    consent_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consent_version: Mapped[str | None] = mapped_column(String(20))
    notes: Mapped[str | None] = mapped_column(Text)  # บันทึกของเจ้าหน้าที่

    line_accounts: Mapped[list["LineAccount"]] = relationship(back_populates="patient")


class LineAccount(TimestampMixin, Base):
    __tablename__ = "line_accounts"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    line_user_id: Mapped[str] = mapped_column(String(64), unique=True)
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patients.id", ondelete="SET NULL"), index=True)
    display_name: Mapped[str | None] = mapped_column(String(255))
    picture_url: Mapped[str | None] = mapped_column(String(1024))
    is_following: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    chat_mode: Mapped[ChatMode] = mapped_column(
        str_enum(ChatMode, "chat_mode"), default=ChatMode.GENERAL, server_default=ChatMode.GENERAL.value
    )
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    patient: Mapped[Patient | None] = relationship(back_populates="line_accounts")


class IntakeSource(enum.StrEnum):
    FORM = "form"    # จากฟอร์มลงทะเบียน
    CHAT = "chat"    # จากการซักประวัติในแชท
    STAFF = "staff"  # เจ้าหน้าที่กรอกให้


class IntakeRecord(Base):
    """ข้อมูลซักประวัติ 1 รอบ (โรคประจำตัว ยา การขับถ่าย อาหาร อาการ ฯลฯ) เก็บเป็น JSONB"""

    __tablename__ = "intake_records"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    source: Mapped[IntakeSource] = mapped_column(str_enum(IntakeSource, "intake_source"))
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
