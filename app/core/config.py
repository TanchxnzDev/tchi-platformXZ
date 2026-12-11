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

    # ลิงก์เพิ่มเพื่อน LINE OA (เช่น https://lin.ee/xxxx) — ยังไม่ตั้งค่า ปุ่มจะชี้ไปที่ส่วน "ติดต่อ"
    line_add_friend_url: str = "#contact"

    @property
    def is_dev(self) -> bool:
        return self.app_env == "dev"


@lru_cache
def get_settings() -> Settings:
    """โหลดค่าครั้งเดียวแล้วเก็บไว้ใช้ซ้ำ"""
    return Settings()
