"""ข้อความที่น้องฟ้าส่ง (แก้ข้อความได้ที่ไฟล์นี้ที่เดียว)"""

from typing import Any

from app.core.config import get_settings
from app.line.client import text_message

# ยังไม่ชวนให้ "พิมพ์คุย" จนกว่า AI จะตอบได้ (Phase 7) — ไม่งั้นคนไข้พิมพ์มาแล้วเงียบ
WELCOME_TEXT = (
    "สวัสดีค่ะ 🌿 น้องฟ้ายินดีต้อนรับค่ะ\n\n"
    "น้องฟ้าเป็นผู้ช่วยดูแลสุขภาพองค์รวมของคลินิก "
    "ช่วยประเมินสุขภาพครบ 39 แกน และส่งคำแนะนำจากทีมคลินิกให้ทาง LINE นี้ค่ะ"
)
NOT_READY_TEXT = "ขออภัยค่ะ เมนูนี้กำลังเตรียมเปิดให้บริการนะคะ 🙏"
REGISTER_NOT_READY_TEXT = "ขออภัยค่ะ ระบบลงทะเบียนยังไม่เปิดให้บริการนะคะ 🙏"


def register_message() -> dict[str, Any]:
    """ข้อความพร้อมปุ่มเปิดฟอร์มลงทะเบียนใน LINE"""
    settings = get_settings()
    if not settings.registration_ready:
        return text_message(REGISTER_NOT_READY_TEXT)
    return {
        "type": "template",
        "altText": "ลงทะเบียนกับน้องฟ้า",
        "template": {
            "type": "buttons",
            "text": "กดปุ่มด้านล่างเพื่อลงทะเบียนนะคะ ใช้เวลาประมาณ 3 นาทีค่ะ",
            "actions": [{"type": "uri", "label": "ลงทะเบียน", "uri": settings.liff_url}],
        },
    }


def welcome_messages() -> list[dict[str, Any]]:
    messages = [text_message(WELCOME_TEXT)]
    if get_settings().registration_ready:
        messages.append(register_message())
    return messages
