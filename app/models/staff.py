"""เจ้าหน้าที่ / แอดมิน (แทนรหัส admin ที่ hardcode ใน admin_login.php เดิม)"""

import enum
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, SmallInteger, String, func
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, str_enum


class StaffRole(enum.StrEnum):
    ADMIN = "admin"      # จัดการทุกอย่าง รวมถึงบัญชีเจ้าหน้าที่
    CLINICIAN = "clinician"  # ดู/ตรวจผลวิเคราะห์ ตอบแชท
    VIEWER = "viewer"    # ดูอย่างเดียว


class StaffUser(TimestampMixin, Base):
    __tablename__ = "staff_users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    display_name: Mapped[str] = mapped_column(String(100))
    # hash แบบ argon2 — ไม่มีการเก็บรหัสผ่านจริง
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[StaffRole] = mapped_column(str_enum(StaffRole, "staff_role"), default=StaffRole.CLINICIAN)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    # กันเดารหัส: นับครั้งที่ผิด แล้วล็อกชั่วคราว
    failed_login_count: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StaffSession(Base):
    """session ของเจ้าหน้าที่ เก็บฝั่ง server

    cookie เก็บแค่ token สุ่ม ส่วน DB เก็บ hash ของ token (sha256)
    → ถ้า DB รั่ว ก็เอา hash ไปใช้แทน cookie ไม่ได้
    → ออกจากระบบ / ปิดบัญชี = ยกเลิก session ได้ทันที (ต่างจาก cookie ที่เซ็นแล้วเก็บข้อมูลเอง)
    """

    __tablename__ = "staff_sessions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff_users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ip_address: Mapped[str | None] = mapped_column(INET)
    user_agent: Mapped[str | None] = mapped_column(String(500))

    staff: Mapped[StaffUser] = relationship()
