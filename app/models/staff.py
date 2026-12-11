"""เจ้าหน้าที่ / แอดมิน (แทนรหัส admin ที่ hardcode ใน admin_login.php เดิม)"""

import enum
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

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
