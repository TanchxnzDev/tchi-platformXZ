"""ลงทะเบียนคนไข้ผ่าน LIFF (หน้าเว็บที่เปิดใน LINE)

GET  /register         ฟอร์ม
POST /register/status  บัญชี LINE นี้ลงทะเบียนแล้วหรือยัง
POST /register/submit  ส่งฟอร์ม

ไม่ใช้ cookie: ทุกคำขอแนบ ID token ของ LINE ใน body จึงไม่มีช่องให้ทำ CSRF
"""

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.content import registration as content
from app.core.config import get_settings
from app.core.db import get_session
from app.core.templating import templates
from app.line.liff import InvalidIdToken, LiffUnavailable, LiffUser, verify_id_token
from app.routers.admin_deps import client_info
from app.schemas.registration import RegistrationForm, field_errors, today_th
from app.services.registration import AlreadyRegistered, CitizenIdTaken, find_registered_patient, register_patient

log = logging.getLogger(__name__)
router = APIRouter(prefix="/register", include_in_schema=False)

Verifier = Callable[[str], Awaitable[LiffUser]]


class StatusBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id_token: str = Field(min_length=1, max_length=5000)


class SubmitBody(StatusBody):
    form: dict[str, Any]


def get_verifier() -> Verifier:
    """ใช้กับ Depends เพื่อให้ test แทนที่ด้วยตัวปลอมได้"""
    return verify_id_token


async def identify(id_token: str, verifier: Verifier) -> LiffUser:
    if not get_settings().registration_ready:
        raise HTTPException(status_code=503, detail="ระบบลงทะเบียนยังไม่เปิดให้บริการ")
    try:
        return await verifier(id_token)
    except InvalidIdToken as exc:
        log.info("ID token ไม่ผ่าน: %s", exc)
        raise HTTPException(status_code=401, detail="หมดเวลาการยืนยันตัวตน กรุณาเปิดหน้านี้ใหม่จาก LINE") from None
    except LiffUnavailable as exc:
        log.warning("ติดต่อ LINE เพื่อตรวจ ID token ไม่ได้: %s", exc)
        raise HTTPException(status_code=503, detail="ติดต่อ LINE ไม่ได้ชั่วคราว กรุณาลองใหม่อีกครั้ง") from None


@router.get("", response_class=HTMLResponse)
async def register_page(request: Request):
    settings = get_settings()
    return templates.TemplateResponse(
        request,
        "register.html",
        {
            "page_title": "ลงทะเบียน — TCHI",
            "ready": settings.registration_ready,
            "liff_id": settings.liff_id,
            "this_year": today_th().year,
            "content": content,
        },
        status_code=200 if settings.registration_ready else 503,
    )


@router.post("/status")
async def status(body: StatusBody, db: AsyncSession = Depends(get_session), verifier: Verifier = Depends(get_verifier)):
    user = await identify(body.id_token, verifier)
    return {"registered": await find_registered_patient(db, user.line_user_id) is not None}


@router.post("/submit")
async def submit(
    request: Request,
    body: SubmitBody,
    db: AsyncSession = Depends(get_session),
    verifier: Verifier = Depends(get_verifier),
):
    user = await identify(body.id_token, verifier)
    try:
        form = RegistrationForm.model_validate(body.form)
    except ValidationError as exc:
        return JSONResponse({"errors": field_errors(exc)}, status_code=422)

    try:
        await register_patient(db, user, form, client_info(request))
    except AlreadyRegistered:
        return {"status": "already_registered"}
    except CitizenIdTaken:
        raise HTTPException(
            status_code=409, detail="ลงทะเบียนอัตโนมัติไม่สำเร็จ กรุณาติดต่อเจ้าหน้าที่คลินิกเพื่อตรวจสอบข้อมูล"
        ) from None
    return {"status": "registered"}
