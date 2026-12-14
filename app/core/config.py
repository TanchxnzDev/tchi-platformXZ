"""ค่าตั้งค่าของระบบ อ่านจากไฟล์ .env (หรือ environment variable ของเครื่อง)

ทำไมใช้ pydantic-settings:
- ตรวจชนิดข้อมูลให้อัตโนมัติ (เช่น APP_ENV ต้องเป็น dev หรือ prod เท่านั้น)
- ไม่มีค่า secret ฝังในโค้ด (ต่างจาก config_db.php เดิมที่มีรหัส DB เป็นค่า fallback)
"""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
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

    # --- ลงทะเบียนผ่าน LIFF (LINE Login channel — ต้องอยู่ Provider เดียวกับ Messaging API) ---
    line_login_channel_id: str | None = None  # ใช้ตรวจว่า ID token ออกให้แอปของเราจริง
    liff_id: str | None = None                # เช่น 1234567890-AbcdEfgh

    # --- กุญแจปกป้องเลขบัตรประชาชน (หายแล้วถอดข้อมูลเดิมไม่ได้ → ต้องสำรองไว้) ---
    citizen_id_encryption_key: SecretStr | None = None  # Fernet key
    citizen_id_hmac_key: SecretStr | None = None        # ข้อความสุ่มยาว ≥ 32 ตัว

    # --- น้องฟ้า (AI บนเครื่องในคลินิก) ---
    # off = ไม่ตอบแชทเลย, test = ตอบเฉพาะบัญชีใน ai_chat_test_accounts, on = ตอบทุกคน
    ai_chat_mode: Literal["off", "test", "on"] = "off"
    ai_chat_test_accounts: str = ""               # id ในตาราง line_accounts คั่นด้วย , เช่น 1,5
    ai_worker_token: SecretStr | None = None      # ≥ 32 ตัวอักษร ตรงกับ worker/.env บนเครื่อง AI

    # ลิงก์เพิ่มเพื่อน LINE OA (เช่น https://lin.ee/xxxx) — ยังไม่ตั้งค่า ปุ่มจะชี้ไปที่ส่วน "ติดต่อ"
    line_add_friend_url: str = "#contact"

    @property
    def liff_url(self) -> str | None:
        return f"https://liff.line.me/{self.liff_id}" if self.liff_id else None

    @property
    def registration_ready(self) -> bool:
        """ตั้งค่าครบพอจะเปิดรับลงทะเบียนหรือยัง"""
        return all(
            (self.line_login_channel_id, self.liff_id, self.citizen_id_encryption_key, self.citizen_id_hmac_key)
        )

    def ai_chat_enabled_for(self, line_account_id: int) -> bool:
        if self.ai_chat_mode == "test":
            return str(line_account_id) in {x.strip() for x in self.ai_chat_test_accounts.split(",")}
        return self.ai_chat_mode == "on"

    @property
    def is_dev(self) -> bool:
        return self.app_env == "dev"


@lru_cache
def get_settings() -> Settings:
    """โหลดค่าครั้งเดียวแล้วเก็บไว้ใช้ซ้ำ"""
    return Settings()
