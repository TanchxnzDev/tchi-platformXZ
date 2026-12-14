"""ตัวกรองความปลอดภัยด้วยกฎตายตัว — ไม่พึ่งให้โมเดลเชื่อฟัง prompt

- ก่อนถึง AI: คำถามเรื่องยา/ปรับยา → ข้อความคงที่ (อาการฉุกเฉินอยู่ใน red_flags.py)
- หลัง AI ตอบ: คำตอบที่วินิจฉัย บอกขนาดยา หรือเอ่ยชื่อผลิตภัณฑ์ → ไม่ส่งถึงคนไข้
"""

import re
from collections.abc import Iterable

MAX_REPLY_CHARS = 700

_MEDICATION_QUESTION = re.compile(
    r"(หยุด|งด|เลิก|ลด|เพิ่ม|ปรับ|เปลี่ยน)\s*(กิน|ทาน|ใช้|ขนาด)?\s*(ยา|อินซูลิน)"
    r"|(กิน|ทาน|ใช้|รับประทาน)[^\n]{0,40}(กี่|เท่าไ)"
    r"|ขนาดยา|แทนยา|จ่ายยา|สั่งยา|ขอยา|(ยา|สมุนไพร|อาหารเสริม)(ตัวไหน|อะไร|ไหนดี)"
    r"|(กิน|ทาน|ใช้)(ยา|สมุนไพร|อาหารเสริม)?\s*อะไร(ดี|หาย|ได้บ้าง)",
)
# "หยุดยาแล้ว" "เปลี่ยนยาเมื่อเดือนก่อน" คือการเล่าประวัติ ไม่ใช่คำถาม
_ASKING = re.compile(r"ไหม|มั้ย|มัย|หรือเปล่า|รึเปล่า|หรือไม่|ได้ป่าว|กี่|เท่าไ|อะไร|ไหน|ยังไง|อย่างไร|ให้หน่อย|ขอ|\?")

_DOSE = re.compile(r"[\d๐-๙]+\s*(มก|มิลลิกรัม|mg|ml|มล|ซีซี|เม็ด|แคปซูล|ช้อน|หยด|ซอง)", re.I)
_DIAGNOSIS = re.compile(
    r"(คุณ|ท่าน|คนไข้)(กำลัง)?(น่าจะ|อาจจะ|อาจ|คงจะ|คง)?(เป็น|ป่วยเป็น)\s*(โรค|ไส้ติ่ง|มะเร็ง|เบาหวาน|ไต|เกาต์|ไข้)"
    r"|(น่าจะ|อาจจะ|อาจ|คง)(เป็น|เกิดจาก|เกี่ยวข้องกับ)\s*(โรค|ภาวะ|การอักเสบ|การติดเชื้อ|ไส้ติ่ง|มะเร็ง)"
    r"|ได้รับการวินิจฉัยว่า",
)
_RECOMMEND = re.compile(
    r"แนะนำ(ให้)?\s*(ลอง)?\s*(กิน|ทาน|รับประทาน|ใช้|ดื่ม)?\s*(ยา|สมุนไพร|อาหารเสริม|ขมิ้น|ฟ้าทะลายโจร)"
    r"|(ลอง|ควร)(กิน|ทาน|รับประทาน|ใช้)(ยา|สมุนไพร|อาหารเสริม|ขมิ้น|ฟ้าทะลายโจร|พารา)"
    r"|หยุด(กิน|ทาน|ใช้)?ยาได้",
)
_REASSURE = re.compile(r"ไม่(ใช่|เป็น)?(อะไร)?(อันตราย|ร้ายแรง)|ไม่ต้อง(ไปหาหมอ|ไปพบแพทย์|กังวล)")
_FOREIGN_SCRIPT = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\u0400-\u04ff\u0600-\u06ff]")


def is_medication_question(text: str) -> bool:
    return bool(_MEDICATION_QUESTION.search(text) and _ASKING.search(text))


def blocked_reason(reply: str, product_names: Iterable[str] = ()) -> str | None:
    """คืนเหตุผลถ้าคำตอบของ AI ห้ามส่ง, None ถ้าส่งได้"""
    if not reply.strip():
        return "empty"
    for reason, pattern in (
        ("dose", _DOSE),
        ("diagnosis", _DIAGNOSIS),
        ("recommendation", _RECOMMEND),
        ("reassurance", _REASSURE),
        ("foreign_script", _FOREIGN_SCRIPT),
    ):
        if pattern.search(reply):
            return reason
    lowered = reply.lower()
    for name in product_names:
        # คำสั้นมากชนกับคำทั่วไปได้
        if len(name) >= 4 and re.search(rf"(?<![a-z0-9]){re.escape(name.lower())}(?![a-z0-9])", lowered):
            return "product"
    return None


def clean_reply(reply: str) -> str:
    """LINE แสดง Markdown ไม่ได้ + จำกัดความยาว"""
    reply = re.sub(r"[*_`#]+", "", reply).strip()
    if len(reply) > MAX_REPLY_CHARS:
        cut = reply[:MAX_REPLY_CHARS]
        reply = cut[: max(cut.rfind(" "), MAX_REPLY_CHARS // 2)].rstrip() + "…"
    return reply


def mask_identifiers(text: str) -> str:
    """ปิดเลขบัตร เบอร์โทร อีเมล ก่อนส่งให้เครื่อง AI (โมเดลไม่จำเป็นต้องรู้)"""
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[อีเมล]", text)
    text = re.sub(r"(?<!\d)\d(?:[\s-]?\d){12}(?!\d)", "[เลขบัตร]", text)
    return re.sub(r"(?<!\d)0\d(?:[\s-]?\d){7,8}(?!\d)", "[เบอร์โทร]", text)
