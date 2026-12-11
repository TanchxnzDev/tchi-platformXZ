"""ค่าตั้งค่าของระบบ อ่านจากไฟล์ .env (หรือ environment variable ของเครื่อง)

ทำไมใช้ pydantic-settings:
- ตรวจชนิดข้อมูลให้อัตโนมัติ (เช่น APP_ENV ต้องเป็น dev หรือ prod เท่านั้น)
- ไม่มีค่า secret ฝังในโค้ด (ต่างจาก config_db.php เดิมที่มีรหัส DB เป็นค่า fallback)
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["dev", "prod"] = "dev"
    app_name: str = "TCHI"

    # เช่น postgresql+asyncpg://tchi:รหัส@localhost:5432/tchi — ไม่มีค่า default เพราะมีรหัสผ่าน
    database_url: str | None = None

    # --- หลังบ้าน: session / การล็อกบัญชี ---
    # Secure cookie: เบราว์เซอร์ส่ง cookie เฉพาะ https (localhost ถือว่าปลอดภัย จึงใช้ได้ตอน dev)
    session_cookie_secure: bool = True
    session_idle_minutes: int = 30       # ไม่ใช้งานเกินนี้ → ต้อง login ใหม่
    session_max_hours: int = 12          # อายุสูงสุดของ session แม้ใช้งานต่อเนื่อง
    login_max_failures: int = 5          # ใส่รหัสผิดติดกันกี่ครั้งถึงล็อก
    login_lock_minutes: int = 15

    # --- LINE Messaging API (จาก LINE Developers Console → Messaging API) ---
    line_channel_secret: str | None = None        # ใช้ตรวจลายเซ็น webhook
    line_channel_access_token: str | None = None  # ใช้ส่งข้อความ
    line_api_base: str = "https://api.line.me"

    # ลิงก์เพิ่มเพื่อน LINE OA (เช่น https://lin.ee/xxxx) — ยังไม่ตั้งค่า ปุ่มจะชี้ไปที่ส่วน "ติดต่อ"
    line_add_friend_url: str = "#contact"

    @property
    def is_dev(self) -> bool:
        return self.app_env == "dev"


@lru_cache
def get_settings() -> Settings:
    """โหลดค่าครั้งเดียวแล้วเก็บไว้ใช้ซ้ำ"""
    return Settings()
