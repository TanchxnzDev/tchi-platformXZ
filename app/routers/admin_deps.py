"""ตัวช่วยของหน้าแอดมิน: ตรวจ login, ตรวจสิทธิ์, CSRF, ข้อมูล client

CSRF (Cross-Site Request Forgery) = เว็บอื่นหลอกให้เบราว์เซอร์ของแอดมินส่งฟอร์มมาที่ระบบเรา
วิธีกัน (double-submit cookie): ใส่ token สุ่มไว้ทั้งใน cookie และในฟอร์ม → ตอนรับฟอร์มต้องตรงกัน
เว็บอื่นอ่าน cookie ของเราไม่ได้ จึงใส่ token ที่ถูกต้องในฟอร์มไม่ได้
"""

import ipaddress
from collections.abc import Callable
from urllib.parse import quote

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_session
from app.core.security import new_token, tokens_match
from app.models import StaffUser
from app.models.staff import StaffRole
from app.services.auth import ClientInfo, get_staff_by_token

SESSION_COOKIE = "tchi_admin_session"
CSRF_COOKIE = "tchi_csrf"


class LoginRequired(Exception):
    def __init__(self, next_path: str):
        self.next_path = next_path


def valid_ip(value: str | None) -> str | None:
    """เก็บเฉพาะ IP ที่ถูกต้อง (บางกรณี host ไม่ใช่ IP เช่น unix socket / test client)"""
    try:
        return str(ipaddress.ip_address(value)) if value else None
    except ValueError:
        return None


def client_info(request: Request) -> ClientInfo:
    # หลัง Nginx: ให้ uvicorn รันด้วย --proxy-headers เพื่อให้ request.client เป็น IP จริงของผู้ใช้
    return ClientInfo(
        ip=valid_ip(request.client.host if request.client else None),
        user_agent=request.headers.get("user-agent"),
    )


def safe_next(path: str | None) -> str:
    """กัน open redirect: ยอมให้กลับไปได้เฉพาะหน้าภายใน /admin"""
    if path and path.startswith("/admin") and not path.startswith("//") and "\\" not in path:
        return path
    return "/admin"


def login_redirect_url(next_path: str) -> str:
    return f"/admin/login?next={quote(safe_next(next_path))}"


async def current_staff(request: Request, db: AsyncSession = Depends(get_session)) -> StaffUser:
    staff = await get_staff_by_token(db, request.cookies.get(SESSION_COOKIE))
    if staff is None:
        raise LoginRequired(request.url.path)
    await db.commit()  # บันทึก last_seen_at (ต่ออายุ idle timeout)
    request.state.staff = staff
    return staff


def require_roles(*roles: StaffRole) -> Callable:
    async def checker(staff: StaffUser = Depends(current_staff)) -> StaffUser:
        if staff.role not in roles:
            raise HTTPException(status_code=403, detail="ไม่มีสิทธิ์เข้าถึงหน้านี้")
        return staff

    return checker


# ---------------------------------------------------------------- CSRF


def csrf_token_for(request: Request) -> str:
    """token ที่จะใส่ในฟอร์ม (ใช้ของเดิมใน cookie ถ้ามี)"""
    return request.cookies.get(CSRF_COOKIE) or new_token()


def set_csrf_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        CSRF_COOKIE,
        token,
        httponly=True,
        secure=get_settings().session_cookie_secure,
        samesite="strict",
        path="/admin",
    )


def verify_csrf(request: Request, form_token: str | None) -> None:
    if not tokens_match(request.cookies.get(CSRF_COOKIE), form_token):
        raise HTTPException(status_code=400, detail="แบบฟอร์มหมดอายุ กรุณาโหลดหน้าใหม่แล้วลองอีกครั้ง")


def set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=settings.session_max_hours * 3600,
        httponly=True,  # JavaScript อ่านไม่ได้ → กันขโมย cookie ผ่าน XSS
        secure=settings.session_cookie_secure,
        samesite="lax",
        path="/admin",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/admin")
