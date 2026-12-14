"""คุยกับ LINE Messaging API (เขียนเองแบบบาง ๆ แทน line-bot-sdk)

ทำไมไม่ใช้ SDK: ใช้แค่ 4–5 endpoint, SDK ดึง aiohttp และ dependency อื่นเข้ามาเยอะ
ส่วนตรงนี้อ่านจบในไฟล์เดียว เห็นทุก request ที่ส่งออก (กฎ NO MAGIC)

เอกสาร: https://developers.line.biz/en/reference/messaging-api/
"""

import base64
import hashlib
import hmac
import logging
from typing import Any

import httpx2 as httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)


def verify_signature(body: bytes, signature: str | None, channel_secret: str) -> bool:
    """LINE เซ็น body ด้วย HMAC-SHA256 (key = channel secret) แล้วส่งมาใน header X-Line-Signature
    ถ้าไม่ตรง แปลว่าไม่ได้มาจาก LINE → ต้องปฏิเสธ"""
    if not signature:
        return False
    expected = base64.b64encode(hmac.new(channel_secret.encode(), body, hashlib.sha256).digest()).decode()
    return hmac.compare_digest(expected, signature)


def text_message(text: str) -> dict[str, Any]:
    return {"type": "text", "text": text[:5000]}  # LINE จำกัด 5,000 ตัวอักษร


class LineApiError(Exception):
    pass


class LineClient:
    def __init__(self, access_token: str, base_url: str = "https://api.line.me", transport: Any = None):
        self._client = httpx.AsyncClient(
            base_url=base_url,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10.0,
            transport=transport,
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        res = await self._client.post(path, json=payload)
        if res.status_code >= 400:
            # ไม่ log payload (อาจมีข้อความของคนไข้) — log แค่ path + status + error ของ LINE
            raise LineApiError(f"{path} → HTTP {res.status_code}: {res.text[:300]}")
        return res.json() if res.content else {}

    async def reply(self, reply_token: str, messages: list[dict[str, Any]]) -> dict[str, Any]:
        """ตอบกลับ event (ฟรี ไม่นับโควตา) — reply token ใช้ได้ครั้งเดียว ภายในเวลาสั้น ๆ"""
        return await self._post("/v2/bot/message/reply", {"replyToken": reply_token, "messages": messages[:5]})

    async def push(self, to: str, messages: list[dict[str, Any]]) -> dict[str, Any]:
        """ส่งข้อความหาผู้ใช้เมื่อไหร่ก็ได้ (นับโควตาข้อความของ OA)"""
        return await self._post("/v2/bot/message/push", {"to": to, "messages": messages[:5]})

    async def show_loading(self, user_id: str, seconds: int = 30) -> None:
        """แสดงจุด … ว่ากำลังพิมพ์ (หายเองเมื่อมีข้อความใหม่)"""
        await self._post("/v2/bot/chat/loading/start", {"chatId": user_id, "loadingSeconds": seconds})

    async def get_profile(self, user_id: str) -> dict[str, Any] | None:
        res = await self._client.get(f"/v2/bot/profile/{user_id}")
        if res.status_code == 200:
            return res.json()
        log.warning("get_profile → HTTP %s", res.status_code)
        return None

    async def raw(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        """ใช้ใน script จัดการ rich menu"""
        return await self._client.request(method, path, **kwargs)


_client: LineClient | None = None


def get_line_client() -> LineClient:
    """ใช้กับ FastAPI Depends (ใน test แทนที่ด้วยตัวปลอมได้)"""
    global _client
    if _client is None:
        settings = get_settings()
        if not settings.line_channel_access_token:
            raise LineApiError("ยังไม่ได้ตั้งค่า LINE_CHANNEL_ACCESS_TOKEN")
        _client = LineClient(settings.line_channel_access_token, settings.line_api_base)
    return _client


async def close_line_client() -> None:
    global _client
    if _client is not None:
        await _client.close()
        _client = None
