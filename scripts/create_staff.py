"""สร้าง / รีเซ็ตรหัสผ่านบัญชีเจ้าหน้าที่ (ใช้ครั้งแรกเพื่อสร้างแอดมินคนแรก)

ใช้:
    python -m uv run python scripts/create_staff.py --username admin --name "ชื่อที่แสดง" --role admin
    python -m uv run python scripts/create_staff.py --username admin --reset-password

รหัสผ่านพิมพ์ในหน้าต่าง (ไม่แสดงบนจอ และไม่อยู่ในประวัติคำสั่ง)
หรือส่งผ่าน environment variable ด้วย --password-env ชื่อตัวแปร (ใช้กับระบบอัตโนมัติ)
"""

import argparse
import asyncio
import getpass
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.core.db import dispose_engine, get_sessionmaker  # noqa: E402
from app.core.security import hash_password, validate_new_password  # noqa: E402
from app.models import StaffSession, StaffUser  # noqa: E402
from app.models.staff import StaffRole  # noqa: E402
from app.services.auth import utcnow  # noqa: E402


def read_password(env_name: str | None) -> str:
    if env_name:
        password = os.environ.get(env_name, "")
        if not password:
            raise SystemExit(f"ไม่พบค่าใน environment variable {env_name}")
    else:
        password = getpass.getpass("รหัสผ่านใหม่: ")
        if password != getpass.getpass("ยืนยันรหัสผ่าน: "):
            raise SystemExit("รหัสผ่านไม่ตรงกัน")
    if error := validate_new_password(password):
        raise SystemExit(error)
    return password


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--username", required=True)
    parser.add_argument("--name", help="ชื่อที่แสดง (ตอนสร้างใหม่)")
    parser.add_argument("--role", choices=[r.value for r in StaffRole], default=StaffRole.CLINICIAN.value)
    parser.add_argument("--reset-password", action="store_true", help="ตั้งรหัสผ่านใหม่ให้บัญชีที่มีอยู่")
    parser.add_argument("--password-env", help="อ่านรหัสผ่านจาก environment variable นี้")
    args = parser.parse_args()
    username = args.username.strip().lower()

    async with get_sessionmaker()() as db, db.begin():
        staff = (await db.execute(select(StaffUser).where(StaffUser.username == username))).scalar_one_or_none()
        if args.reset_password:
            if staff is None:
                raise SystemExit(f"ไม่พบบัญชี {username}")
            staff.password_hash = hash_password(read_password(args.password_env))
            staff.failed_login_count = 0
            staff.locked_until = None
            # รีเซ็ตรหัส = ออกจากระบบทุกเครื่อง
            sessions = (await db.execute(select(StaffSession).where(StaffSession.staff_id == staff.id))).scalars()
            for s in sessions:
                s.revoked_at = s.revoked_at or utcnow()
            print(f"ตั้งรหัสผ่านใหม่ให้ {username} แล้ว (ออกจากระบบทุกเครื่อง)")
        else:
            if staff is not None:
                raise SystemExit(f"มีบัญชี {username} อยู่แล้ว — ใช้ --reset-password ถ้าต้องการเปลี่ยนรหัส")
            db.add(
                StaffUser(
                    username=username,
                    display_name=args.name or username,
                    password_hash=hash_password(read_password(args.password_env)),
                    role=StaffRole(args.role),
                )
            )
            print(f"สร้างบัญชี {username} ({args.role}) แล้ว")
    await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
