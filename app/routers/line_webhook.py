"""รับ webhook จาก LINE: POST /line/webhook

ลำดับ: ตรวจลายเซ็น → แปลง JSON → ตอบ 200 ทันที → จัดการ event เบื้องหลัง
"""

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import ValidationError

from app.core.config import get_settings
from app.line.client import LineClient, get_line_client, verify_signature
from app.line.events import WebhookBody
from app.line.handlers import process_events

log = logging.getLogger(__name__)
router = APIRouter()

MAX_BODY_BYTES = 1_000_000


def optional_line_client() -> LineClient | None:
    """ไม่มี access token → ยังรับและบันทึก event ได้ แค่ส่งข้อความตอบไม่ได้"""
    try:
        return get_line_client()
    except Exception:
        return None


@router.post("/line/webhook", include_in_schema=False)
async def line_webhook(
    request: Request,
    background: BackgroundTasks,
    line: LineClient | None = Depends(optional_line_client),
):
    secret = get_settings().line_channel_secret
    if not secret:
        raise HTTPException(status_code=503, detail="LINE channel not configured")

    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        raise HTTPException(status_code=413, detail="Payload too large")
    if not verify_signature(body, request.headers.get("x-line-signature"), secret):
        log.warning("ลายเซ็น LINE ไม่ถูกต้อง (ip=%s)", request.client.host if request.client else "?")
        raise HTTPException(status_code=400, detail="Invalid signature")

    try:
        payload = WebhookBody.model_validate_json(body)
    except ValidationError:
        raise HTTPException(status_code=400, detail="Invalid payload") from None

    # ปุ่ม "Verify" ใน LINE Developers Console ส่ง events ว่างมา → ตอบ 200 เฉย ๆ
    if payload.events:
        background.add_task(process_events, payload.events, line)
    return {"status": "ok"}
