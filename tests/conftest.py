"""ตั้งค่ากลางของ test

- test ที่ใช้ฐานข้อมูลจะใช้ TEST_DATABASE_URL (ฐาน tchi_test แยกจาก dev) เท่านั้น
- ถ้าไม่ได้ตั้งค่า / ต่อไม่ได้ → test กลุ่มนั้นถูกข้าม (skip) test อื่นยังรันได้
"""

import os
import secrets
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from dotenv import dotenv_values

_env = dotenv_values(Path(__file__).resolve().parent.parent / ".env")
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL") or _env.get("TEST_DATABASE_URL")

# LINE: ใช้ secret ทดสอบ และไม่มี access token จริง → test ไม่มีทางส่งข้อความถึง LINE จริง
os.environ["LINE_CHANNEL_SECRET"] = "test-channel-secret"
os.environ["LINE_CHANNEL_ACCESS_TOKEN"] = ""

# ลงทะเบียน: ค่าทดสอบล้วน (กุญแจสุ่มใหม่ทุกครั้งที่รัน)
os.environ["LINE_LOGIN_CHANNEL_ID"] = "1234567890"
os.environ["AI_CHAT_MODE"] = "off"  # test ที่ใช้ AI เปิดเอง
os.environ["LIFF_ID"] = "1234567890-testtest"
os.environ["CITIZEN_ID_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
os.environ["CITIZEN_ID_HMAC_KEY"] = secrets.token_urlsafe(32)

# ต้องตั้งก่อน import app (app อ่านค่าตอน import) — ห้ามให้ test แตะฐาน dev
if TEST_DATABASE_URL:
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
else:
    os.environ.pop("DATABASE_URL", None)
    os.environ["DATABASE_URL"] = ""


@pytest.fixture(scope="session")
def db_client():
    """TestClient ตัวเดียวทั้ง session + portal สำหรับรันโค้ด async (เตรียมข้อมูล) ใน event loop เดียวกับแอป"""
    if not TEST_DATABASE_URL:
        pytest.skip("ไม่ได้ตั้ง TEST_DATABASE_URL")
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app, base_url="https://testserver", follow_redirects=False) as client:
        try:
            client.portal.call(_ping)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"ต่อฐานข้อมูล test ไม่ได้ (เปิด SSH tunnel หรือยัง?): {exc}")
        yield client


async def _ping():
    from sqlalchemy import text

    from app.core.db import get_engine

    async with get_engine().connect() as conn:
        await conn.execute(text("SELECT 1"))
