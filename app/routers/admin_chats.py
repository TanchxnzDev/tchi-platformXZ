"""กล่องแชทของเจ้าหน้าที่: อ่านบทสนทนา + สรุปอาการจาก AI (การตอบกลับจากหน้านี้อยู่ใน Phase 9)"""

from datetime import timedelta, timezone

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.templating import templates
from app.models import AuditLog, LineAccount, Patient, StaffUser
from app.models.logs import ActorType
from app.models.staff import StaffRole
from app.routers.admin_deps import (
    client_info,
    csrf_token_for,
    current_staff,
    require_roles,
    set_csrf_cookie,
    verify_csrf,
)
from app.services import staff_chats
from app.services.chat import emergency_texts

router = APIRouter(prefix="/admin/chats", include_in_schema=False)

BANGKOK = timezone(timedelta(hours=7))  # ไทยไม่มี DST → ไม่ต้องพึ่ง tzdata
templates.env.filters["thai_time"] = lambda value: value.astimezone(BANGKOK).strftime("%d/%m/%Y %H:%M")


def render(request: Request, template: str, staff: StaffUser, **context) -> HTMLResponse:
    token = csrf_token_for(request)
    response = templates.TemplateResponse(request, template, {"staff": staff, "csrf_token": token, **context})
    set_csrf_cookie(response, token)
    return response


def audit_account(db: AsyncSession, request: Request, staff: StaffUser, action: str, account_id: int) -> None:
    """PDPA: ต้องตอบได้ว่าใครเปิดดูข้อมูลคนไข้"""
    client = client_info(request)
    db.add(
        AuditLog(
            actor_type=ActorType.STAFF,
            actor_id=staff.id,
            action=action,
            target_type="line_account",
            target_id=account_id,
            ip_address=client.ip,
            user_agent=(client.user_agent or "")[:500] or None,
        )
    )


async def get_account(db: AsyncSession, account_id: int) -> LineAccount:
    account = await db.get(LineAccount, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="ไม่พบแชทนี้")
    return account


@router.get("", response_class=HTMLResponse)
async def chat_list(
    request: Request, staff: StaffUser = Depends(current_staff), db: AsyncSession = Depends(get_session)
):
    return render(
        request, "admin/chats.html", staff, page_title="กล่องแชท — TCHI Admin", chats=await staff_chats.list_chats(db)
    )


@router.get("/{account_id}", response_class=HTMLResponse)
async def chat_detail(
    account_id: int,
    request: Request,
    staff: StaffUser = Depends(current_staff),
    db: AsyncSession = Depends(get_session),
):
    account = await get_account(db, account_id)
    patient = await db.get(Patient, account.patient_id) if account.patient_id else None
    response = render(
        request,
        "admin/chat_detail.html",
        staff,
        page_title="แชท — TCHI Admin",
        account=account,
        name=staff_chats.account_name(account, patient),
        messages=await staff_chats.recent_messages(db, account_id),
        summaries=await staff_chats.recent_summaries(db, account_id),
        emergency_texts=set(emergency_texts()),
        can_mark_read=staff.role != StaffRole.VIEWER,
    )
    audit_account(db, request, staff, "view_chat", account_id)
    await db.commit()
    return response


@router.post("/{account_id}/read")
async def chat_read(
    account_id: int,
    request: Request,
    up_to_id: int = Form(..., ge=0),
    csrf_token: str = Form(""),
    staff: StaffUser = Depends(require_roles(StaffRole.ADMIN, StaffRole.CLINICIAN)),
    db: AsyncSession = Depends(get_session),
):
    verify_csrf(request, csrf_token)
    await get_account(db, account_id)
    await staff_chats.mark_read(db, account_id, up_to_id)
    audit_account(db, request, staff, "mark_chat_read", account_id)
    await db.commit()
    return RedirectResponse("/admin/chats", status_code=303)
