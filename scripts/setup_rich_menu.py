"""สร้าง Rich Menu (เมนูปุ่มด้านล่างแชท LINE) แล้วตั้งเป็นเมนูหลักของ OA

ใช้:
    python -m uv run python scripts/setup_rich_menu.py --image path/to/menu.png
    python -m uv run python scripts/setup_rich_menu.py --list

รูปเมนู: PNG/JPEG ขนาด 2500×1686 px ไม่เกิน 1 MB แบ่งเป็น 4 ช่อง (2 แถว × 2 คอลัมน์)
    ┌──────────────┬──────────────┐
    │  ลงทะเบียน    │  ผลของฉัน     │
    ├──────────────┼──────────────┤
    │  ปรึกษาน้องฟ้า │  ติดต่อคลินิก  │
    └──────────────┴──────────────┘
ปุ่ม "ลงทะเบียน" เปิดฟอร์ม LIFF ทันที ปุ่มอื่นส่ง postback (action=...) กลับมาที่ webhook
ต้องตั้ง LINE_CHANNEL_ACCESS_TOKEN และ LIFF_ID ใน .env ก่อน
"""

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx2 as httpx  # noqa: E402

from app.core.config import get_settings  # noqa: E402

W, H = 2500, 1686


def area(x: int, y: int, label: str, action: str) -> dict:
    return {
        "bounds": {"x": x, "y": y, "width": W // 2, "height": H // 2},
        "action": {"type": "postback", "label": label, "data": f"action={action}", "displayText": label},
    }


RICH_MENU = {
    "size": {"width": W, "height": H},
    "selected": True,
    "name": "TCHI main menu",
    "chatBarText": "เมนู",
    "areas": [
        area(0, 0, "ลงทะเบียน", "register"),
        area(W // 2, 0, "ผลของฉัน", "my_result"),
        area(0, H // 2, "ปรึกษาน้องฟ้า", "consult"),
        area(W // 2, H // 2, "ติดต่อคลินิก", "contact"),
    ],
}


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--image", type=Path, help="ไฟล์รูปเมนู 2500×1686")
    parser.add_argument("--list", action="store_true", help="แสดง rich menu ที่มีอยู่")
    args = parser.parse_args()

    token = get_settings().line_channel_access_token
    if not token:
        raise SystemExit("ยังไม่ได้ตั้งค่า LINE_CHANNEL_ACCESS_TOKEN ใน .env")
    liff_url = get_settings().liff_url
    headers = {"Authorization": f"Bearer {token}"}

    async with httpx.AsyncClient(headers=headers, timeout=30) as client:
        if args.list:
            res = await client.get("https://api.line.me/v2/bot/richmenu/list")
            res.raise_for_status()
            for m in res.json().get("richmenus", []):
                print(m["richMenuId"], m["name"])
            return

        if not args.image or not args.image.exists():
            raise SystemExit("ต้องระบุ --image ไฟล์รูปเมนู")
        if not liff_url:
            raise SystemExit("ยังไม่ได้ตั้งค่า LIFF_ID ใน .env")
        RICH_MENU["areas"][0]["action"] = {"type": "uri", "label": "ลงทะเบียน", "uri": liff_url}
        data = args.image.read_bytes()
        if len(data) > 1_000_000:
            raise SystemExit("รูปต้องไม่เกิน 1 MB")
        content_type = "image/png" if args.image.suffix.lower() == ".png" else "image/jpeg"

        res = await client.post("https://api.line.me/v2/bot/richmenu", json=RICH_MENU)
        res.raise_for_status()
        menu_id = res.json()["richMenuId"]
        print("สร้างเมนู:", menu_id)

        res = await client.post(
            f"https://api-data.line.me/v2/bot/richmenu/{menu_id}/content",
            content=data,
            headers={"Content-Type": content_type},
        )
        res.raise_for_status()
        print("อัปโหลดรูปแล้ว")

        res = await client.post(f"https://api.line.me/v2/bot/user/all/richmenu/{menu_id}")
        res.raise_for_status()
        print("ตั้งเป็นเมนูหลักแล้ว")


if __name__ == "__main__":
    asyncio.run(main())
