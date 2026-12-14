"""ยืนยันตัวตนคนไข้จากฟอร์ม LIFF

ห้ามเชื่อ LINE user ID ที่หน้าเว็บส่งมาตรง ๆ (ใครก็ปลอมได้)
หน้าเว็บส่ง "ID token" ที่ LINE ออกให้ → เราถาม LINE ว่าจริงไหม → LINE ตอบ user ID กลับมา

เอกสาร: https://developers.line.biz/en/reference/line-login/#verify-id-token
"""

from dataclasses import dataclass
from typing import Any

import httpx2 as httpx

from app.core.config import get_settings

ISSUER = "https://access.line.me"


class InvalidIdToken(Exception):
    """token ปลอม หมดอายุ หรือออกให้แอปอื่น"""


class LiffUnavailable(Exception):
    """ติดต่อ LINE ไม่ได้ชั่วคราว"""


@dataclass(frozen=True)
class LiffUser:
    line_user_id: str
    display_name: str | None = None
    picture_url: str | None = None


async def verify_id_token(id_token: str, transport: Any = None) -> LiffUser:
    settings = get_settings()
    try:
        async with httpx.AsyncClient(base_url=settings.line_api_base, timeout=10.0, transport=transport) as client:
            res = await client.post(
                "/oauth2/v2.1/verify",
                data={"id_token": id_token, "client_id": settings.line_login_channel_id},
            )
    except httpx.HTTPError as exc:
        raise LiffUnavailable(type(exc).__name__) from exc
    if res.status_code >= 500 or res.status_code == 429:
        raise LiffUnavailable(f"HTTP {res.status_code}")
    if res.status_code != 200:
        raise InvalidIdToken(f"HTTP {res.status_code}")

    claims = res.json()
    if claims.get("iss") != ISSUER or claims.get("aud") != settings.line_login_channel_id or not claims.get("sub"):
        raise InvalidIdToken("claims ไม่ตรง")
    return LiffUser(
        line_user_id=claims["sub"],
        display_name=(claims.get("name") or "")[:255] or None,
        picture_url=(claims.get("picture") or "")[:1024] or None,
    )
