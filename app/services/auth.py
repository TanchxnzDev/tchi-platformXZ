"""ตรรกะการเข้าสู่ระบบของเจ้าหน้าที่ (ไม่ผูกกับ HTTP → ทดสอบง่าย)"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    hash_password,
    new_token,
    password_needs_rehash,
    token_hash,
    verify_password,
)
from app.models import AuditLog, StaffSession, StaffUser
from app.models.logs import ActorType


def utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass
class ClientInfo:
    ip: str | None
    user_agent: str | None


async def audit(
    db: AsyncSession,
    action: str,
    client: ClientInfo,
    staff_id: int | None = None,
    detail: dict | None = None,
) -> None:
    db.add(
        AuditLog(
            actor_type=ActorType.STAFF if staff_id else ActorType.SYSTEM,
            actor_id=staff_id,
            action=action,
            target_type="staff_user" if staff_id else None,
            target_id=staff_id,
            ip_address=client.ip,
            user_agent=(client.user_agent or "")[:500] or None,
            detail=detail,
        )
    )


@dataclass
class LoginResult:
    staff: StaffUser | None
    error: str | None = None


GENERIC_ERROR = "ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง"


async def authenticate(db: AsyncSession, username: str, password: str, client: ClientInfo) -> LoginResult:
    """ตรวจรหัสผ่าน + ล็อกบัญชีเมื่อผิดหลายครั้ง + บันทึก audit

    ข้อความ error เหมือนกันทุกกรณี (ไม่บอกว่า username มีอยู่ไหม)
    ยกเว้นกรณีถูกล็อก — ต้องบอก เพื่อให้เจ้าหน้าที่ตัวจริงรู้ว่าต้องรอ
    """
    settings = get_settings()
    username = username.strip().lower()
    staff = (await db.execute(select(StaffUser).where(StaffUser.username == username))).scalar_one_or_none()
    now = utcnow()

    if staff and staff.locked_until and staff.locked_until > now:
        verify_password(None, password)  # ใช้เวลาเท่ากับกรณีอื่น
        await audit(db, "login_blocked_locked", client, staff.id)
        minutes = max(1, int((staff.locked_until - now).total_seconds() // 60) + 1)
        return LoginResult(None, f"บัญชีถูกล็อกชั่วคราว กรุณาลองใหม่ในอีก {minutes} นาที")

    ok = verify_password(staff.password_hash if staff else None, password)

    if not staff or not ok or not staff.is_active:
        if staff:
            staff.failed_login_count += 1
            if staff.failed_login_count >= settings.login_max_failures:
                staff.locked_until = now + timedelta(minutes=settings.login_lock_minutes)
                staff.failed_login_count = 0
                await audit(db, "account_locked", client, staff.id)
        reason = "unknown_user" if not staff else ("inactive" if ok else "bad_password")
        await audit(db, "login_failed", client, staff.id if staff else None, {"reason": reason, "username": username[:50]})
        return LoginResult(None, GENERIC_ERROR)

    staff.failed_login_count = 0
    staff.locked_until = None
    staff.last_login_at = now
    if password_needs_rehash(staff.password_hash):
        staff.password_hash = hash_password(password)
    await audit(db, "login_success", client, staff.id)
    return LoginResult(staff)


async def create_session(db: AsyncSession, staff: StaffUser, client: ClientInfo) -> str:
    """สร้าง session ใหม่ คืน token (ส่งให้เบราว์เซอร์เก็บใน cookie)"""
    settings = get_settings()
    token = new_token()
    db.add(
        StaffSession(
            token_hash=token_hash(token),
            staff_id=staff.id,
            expires_at=utcnow() + timedelta(hours=settings.session_max_hours),
            ip_address=client.ip,
            user_agent=(client.user_agent or "")[:500] or None,
        )
    )
    return token


async def get_staff_by_token(db: AsyncSession, token: str | None) -> StaffUser | None:
    """ตรวจ session จาก cookie: ต้องยังไม่หมดอายุ ไม่ถูกยกเลิก ไม่ idle นานเกิน และบัญชียังใช้งานได้"""
    if not token:
        return None
    settings = get_settings()
    now = utcnow()
    row = (
        await db.execute(
            select(StaffSession, StaffUser)
            .join(StaffUser, StaffUser.id == StaffSession.staff_id)
            .where(StaffSession.token_hash == token_hash(token))
        )
    ).first()
    if row is None:
        return None
    session, staff = row
    idle_limit = session.last_seen_at + timedelta(minutes=settings.session_idle_minutes)
    if session.revoked_at or session.expires_at <= now or idle_limit <= now or not staff.is_active:
        return None
    session.last_seen_at = now
    return staff


async def revoke_session(db: AsyncSession, token: str | None) -> int | None:
    """ออกจากระบบ: ยกเลิก session นี้ คืน staff_id (ไว้บันทึก audit)"""
    if not token:
        return None
    result = await db.execute(
        update(StaffSession)
        .where(StaffSession.token_hash == token_hash(token), StaffSession.revoked_at.is_(None))
        .values(revoked_at=utcnow())
        .returning(StaffSession.staff_id)
    )
    return result.scalar_one_or_none()
