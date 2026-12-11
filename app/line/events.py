"""รูปแบบข้อมูล webhook ของ LINE (เฉพาะช่องที่ใช้ — ช่องอื่นเก็บไว้ได้ด้วย extra="allow")

ตัวอย่าง event: {"type": "message", "replyToken": "...", "source": {"type": "user", "userId": "U..."},
                 "message": {"id": "123", "type": "text", "text": "สวัสดี"}, "webhookEventId": "...", ...}
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)


class Source(_Base):
    type: str
    user_id: str | None = Field(None, alias="userId")


class Message(_Base):
    id: str
    type: str
    text: str | None = None


class DeliveryContext(_Base):
    is_redelivery: bool = Field(False, alias="isRedelivery")


class Event(_Base):
    type: str
    mode: str | None = None  # "active" หรือ "standby"
    timestamp: int | None = None
    source: Source | None = None
    reply_token: str | None = Field(None, alias="replyToken")
    message: Message | None = None
    postback: dict[str, Any] | None = None
    webhook_event_id: str | None = Field(None, alias="webhookEventId")
    delivery_context: DeliveryContext | None = Field(None, alias="deliveryContext")


class WebhookBody(_Base):
    destination: str | None = None
    events: list[Event] = []
