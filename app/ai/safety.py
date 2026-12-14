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


_JUST_YES = re.compile(r"(มี(บ้าง|นิดหน่อย|หมด|ทุกอย่าง|หลายอย่าง)?|ใช่|เป็น|ทั้งหมด|ทุกอย่าง|บางอย่าง)?")
_POLITE = re.compile(r"\s|[.!~]|ค่ะ|คะ|ครับ|คับ|จ้า|จ้ะ|ฮะ")


_HAS_PLACE = re.compile(r"ปวด|เจ็บ|บวม|ชา|ผื่น|คัน|แผล|ก้อน|เมื่อย")
_LIMB = re.compile(r"แขน|ขา|มือ|เท้า|เข่า|ไหล่|ข้อ|สะโพก|น่อง|นิ้ว")
_SIDE = re.compile(r"ซ้าย|ขวา|ข้าง|ทั้งสอง|ทั้ง 2")


def is_grounded(value: object, patient_text: str) -> bool:
    """คำตอบที่ AI ดึงมาต้องมีอยู่ในข้อความของคนไข้จริง — กันโมเดลเดาแล้วระบบข้ามคำถาม"""
    said = re.sub(r"\s", "", patient_text)
    claimed = re.sub(r"\s", "", str(value or ""))
    if not claimed or any(n not in re.findall(r"\d+", patient_text) for n in re.findall(r"\d+", claimed)):
        return False
    if len(claimed) < 4:
        return claimed in said
    grams = [claimed[i : i + 3] for i in range(len(claimed) - 2)]
    return sum(g in said for g in grams) / len(grams) >= 0.7


def needs_location(known: dict, patient_text: str) -> bool:
    if known.get("has_location") is False and not _HAS_PLACE.search(str(known.get("chief_complaint") or "")):
        return False
    if not is_grounded(known.get("location"), patient_text):
        return True
    return bool(_LIMB.search(known["location"]) and not _SIDE.search(patient_text))


def is_question(text: str) -> bool:
    return bool(_ASKING.search(text))


def is_bare_yes(text: str) -> bool:
    """ตอบว่า "มีค่ะ" โดยไม่บอกว่าอาการไหน"""
    return bool(_JUST_YES.fullmatch(_POLITE.sub("", text)))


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
