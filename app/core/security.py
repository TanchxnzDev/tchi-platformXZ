"""เครื่องมือความปลอดภัย: hash รหัสผ่าน, token ของ session, CSRF

- รหัสผ่าน: argon2id (ค่ามาตรฐานของ argon2-cffi) — ช้าโดยตั้งใจ ทำให้เดารหัสแบบ brute force แพงมาก
- token: สุ่ม 32 bytes ด้วย secrets (ปลอดภัยสำหรับงาน security)
- เทียบค่าลับด้วย hmac.compare_digest → ใช้เวลาเท่ากันเสมอ ไม่รั่วข้อมูลผ่านเวลา (timing attack)
"""

import hashlib
import hmac
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()

# hash ของรหัสสุ่ม ใช้ตอน "ไม่พบผู้ใช้" เพื่อให้ใช้เวลาเท่ากับกรณีรหัสผิด
# (ไม่งั้นผู้โจมตีจับเวลาได้ว่า username ไหนมีอยู่จริง)
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))

MIN_PASSWORD_LENGTH = 12


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    """ถ้าวันหน้าเพิ่มความแข็งของ argon2 → hash ใหม่ตอน login สำเร็จ"""
    return _hasher.check_needs_rehash(password_hash)


def validate_new_password(password: str) -> str | None:
    """คืนข้อความ error ถ้ารหัสไม่ผ่าน, None ถ้าผ่าน"""
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"รหัสผ่านต้องยาวอย่างน้อย {MIN_PASSWORD_LENGTH} ตัวอักษร"
    if password.lower() == password or password.upper() == password or not any(c.isdigit() for c in password):
        return "รหัสผ่านต้องมีทั้งตัวพิมพ์ใหญ่ ตัวพิมพ์เล็ก และตัวเลข"
    return None


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def tokens_match(a: str | None, b: str | None) -> bool:
    if not a or not b:
        return False
    return hmac.compare_digest(a.encode(), b.encode())
