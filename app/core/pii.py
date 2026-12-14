"""ปกป้องเลขบัตรประชาชน

- encrypt/decrypt: Fernet (AES + ตรวจการแก้ไข) เก็บแบบถอดกลับได้เมื่อจำเป็น
- hmac: ใช้ค้นหา/กันซ้ำโดยไม่ต้องถอดรหัส (เลขเดียวกันได้ค่าเดิมเสมอ แต่เดาย้อนไม่ได้ถ้าไม่มี key)
"""

import hashlib
import hmac

from cryptography.fernet import Fernet

from app.core.config import get_settings


def _fernet() -> Fernet:
    key = get_settings().citizen_id_encryption_key
    if not key:
        raise RuntimeError("ยังไม่ได้ตั้งค่า CITIZEN_ID_ENCRYPTION_KEY")
    return Fernet(key.get_secret_value())


def encrypt_citizen_id(citizen_id: str) -> bytes:
    return _fernet().encrypt(citizen_id.encode())


def decrypt_citizen_id(token: bytes) -> str:
    return _fernet().decrypt(token).decode()


def citizen_id_hmac(citizen_id: str) -> str:
    key = get_settings().citizen_id_hmac_key
    if not key or len(key) < 32:
        raise RuntimeError("CITIZEN_ID_HMAC_KEY ต้องยาวอย่างน้อย 32 ตัวอักษร")
    return hmac.new(key.get_secret_value().encode(), citizen_id.encode(), hashlib.sha256).hexdigest()


def is_valid_citizen_id(value: str) -> bool:
    """เลข 13 หลัก โดยหลักสุดท้ายเป็นเลขตรวจสอบ → จับการพิมพ์ผิดได้เกือบทั้งหมด"""
    if len(value) != 13 or not (value.isascii() and value.isdigit()) or value[0] == "0":
        return False
    total = sum(int(d) * (13 - i) for i, d in enumerate(value[:12]))
    return (11 - total % 11) % 10 == int(value[12])
