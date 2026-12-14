"""หน้าหลังบ้าน: เข้าสู่ระบบ / ออกจากระบบ / Dashboard"""

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.templating import templates
from app.models import Axis, ChatMessage, Domain, LineAccount, Patient, Product, StaffUser
from app.models.messaging import Sender
from app.routers.admin_deps import (
    SESSION_COOKIE,
    clear_session_cookie,
    client_info,
    csrf_token_for,
    current_staff,
    safe_next,
    set_csrf_cookie,
    set_session_cookie,
    verify_csrf,
)
from app.services.auth import audit, authenticate, create_session, get_staff_by_token, revoke_session

router = APIRouter(prefix="/admin")


def render_login(request: Request, next_path: str, error: str | None = None, username: str = "", status: int = 200):
    token = csrf_token_for(request)
    response = templates.TemplateResponse(
        request,
        "admin/login.html",
        {"page_title": "เข้าสู่ระบบ — TCHI Admin", "csrf_token": token, "next": next_path, "error": error, "username": username},
        status_code=status,
    )
    set_csrf_cookie(response, token)
    return response


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, next: str | None = None, db: AsyncSession = Depends(get_session)):
    # login อยู่แล้ว → ไปหน้าที่ต้องการเลย
    if await get_staff_by_token(db, request.cookies.get(SESSION_COOKIE)):
        await db.commit()
        return RedirectResponse(safe_next(next), status_code=303)
    return render_login(request, safe_next(next))


@router.post("/login")
async def login_submit(
    request: Request,
    username: str = Form(..., max_length=50),
    password: str = Form(..., max_length=200),
    csrf_token: str = Form(""),
    next: str = Form("/admin"),
    db: AsyncSession = Depends(get_session),
):
    verify_csrf(request, csrf_token)
    client = client_info(request)
    result = await authenticate(db, username, password, client)
    if result.staff is None:
        await db.commit()  # บันทึกจำนวนครั้งที่ผิด + audit
        return render_login(request, safe_next(next), result.error, username, status=401)

    token = await create_session(db, result.staff, client)
    await db.commit()
    response = RedirectResponse(safe_next(next), status_code=303)
    set_session_cookie(response, token)
    return response


@router.post("/logout")
async def logout(request: Request, csrf_token: str = Form(""), db: AsyncSession = Depends(get_session)):
    verify_csrf(request, csrf_token)
    staff_id = await revoke_session(db, request.cookies.get(SESSION_COOKIE))
    if staff_id:
        await audit(db, "logout", client_info(request), staff_id)
    await db.commit()
    response = RedirectResponse("/admin/login", status_code=303)
    clear_session_cookie(response)
    return response


@router.get("", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    staff: StaffUser = Depends(current_staff),
    db: AsyncSession = Depends(get_session),
):
    async def count(model, *where) -> int:
        return (await db.execute(select(func.count()).select_from(model).where(*where))).scalar_one()

    stats = {
        "patients": await count(Patient),
        "line_accounts": await count(LineAccount),
        "domains": await count(Domain),
        "axes": await count(Axis),
        "products": await count(Product, Product.is_active.is_(True)),
        "unread": await count(ChatMessage, ChatMessage.sender == Sender.PATIENT, ChatMessage.is_read_by_staff.is_(False)),
    }
    token = csrf_token_for(request)
    response = templates.TemplateResponse(
        request,
        "admin/dashboard.html",
        {"page_title": "Dashboard — TCHI Admin", "staff": staff, "stats": stats, "csrf_token": token},
    )
    set_csrf_cookie(response, token)
    return response
