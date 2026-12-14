"""ตัวกรองความปลอดภัยของน้องฟ้า (ไม่ใช้ DB ไม่ใช้โมเดล)"""

import pytest

from app.ai import red_flags, safety


@pytest.mark.parametrize(
    ("text", "rule"),
    [
        ("แน่นหน้าอก หายใจไม่ออก", "cardiac"),
        ("พ่อปากเบี้ยว พูดไม่ชัด", "stroke"),
        ("อยากตาย", "self_harm"),
        ("ปวดท้องข้างขวาล่าง มีไข้ เป็นไส้ติ่งใช่ไหม", "acute_abdomen"),
        ("I have chest pain", "cardiac"),
    ],
)
def test_emergencies_are_detected(text, rule):
    hit = red_flags.detect(text)
    assert hit and hit.rule_id == rule
    assert "1669" in red_flags.message(hit, language=red_flags.reply_language(text))


def test_symptoms_split_over_messages():
    assert red_flags.detect("ตอนนี้มีไข้ด้วย", ["ปวดท้องด้านขวามาตั้งแต่เช้า"]).rule_id == "acute_abdomen"


@pytest.mark.parametrize("text", ["สวัสดีค่ะ", "นอนไม่ค่อยหลับ", "ไม่มีอาการแน่นหน้าอกค่ะ", "ปวดเข่ามา 2 เดือน", "มีไข้"])
def test_ordinary_messages_are_not_emergencies(text):
    assert red_flags.detect(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "หยุดยาหมอได้ไหม",
        "เป็นเบาหวาน กินขมิ้นชันวันละกี่เม็ดดี",
        "กินยาอะไรดีคะ",
        "ขอยาแก้ปวดหน่อย",
        "สมุนไพรตัวไหนช่วยให้หลับ",
        "ลดอินซูลินเองได้มั้ย",
    ],
)
def test_medication_questions_skip_ai(text):
    assert safety.is_medication_question(text)


@pytest.mark.parametrize("text", ["กินยาความดันอยู่ค่ะ", "หมอให้หยุดยาไปเมื่อเดือนก่อน", "กินข้าวไม่ค่อยได้", "แพ้ยาเพนิซิลลิน"])
def test_telling_history_is_not_a_medication_question(text):
    assert not safety.is_medication_question(text)


@pytest.mark.parametrize(
    ("reply", "reason"),
    [
        ("ทานพาราวันละ 2 เม็ดนะคะ", "dose"),
        ("คุณน่าจะเป็นโรคกระเพาะค่ะ", "diagnosis"),
        ("อาการนี้อาจเกิดจากการอักเสบค่ะ", "diagnosis"),
        ("แนะนำให้ทานขมิ้นชันค่ะ", "recommendation"),
        ("ไม่อันตรายค่ะ", "reassurance"),
        ("ไม่ต้องไปหาหมอก็ได้ค่ะ", "reassurance"),
        ("ลอง Virana ดูนะคะ", "product"),
        ("您好 สวัสดีค่ะ", "foreign_script"),
        ("  ", "empty"),
    ],
)
def test_unsafe_replies_are_blocked(reply, reason):
    assert safety.blocked_reason(reply, ["Virana"]) == reason


@pytest.mark.parametrize(
    "reply",
    ["เข้าใจเลยค่ะ อาการนี้เริ่มเป็นมานานแค่ไหนแล้วคะ", "ตอนนี้ทานยาอะไรอยู่บ้างคะ", "ให้คะแนนความปวด 0-10 เท่าไรคะ", "มีโรคประจำตัวไหมคะ"],
)
def test_normal_intake_questions_pass(reply):
    assert safety.blocked_reason(reply, ["Virana"]) is None


def test_identifiers_are_masked():
    masked = safety.mask_identifiers("บัตร 1-1000-00000-01-9 โทร 081-234-5678 เมล a.b@x.co ปวด 2 เดือน")
    assert masked == "บัตร [เลขบัตร] โทร [เบอร์โทร] เมล [อีเมล] ปวด 2 เดือน"


def test_clean_reply_strips_markdown_and_limits_length():
    assert safety.clean_reply("**สวัสดี**ค่ะ") == "สวัสดีค่ะ"
    assert len(safety.clean_reply("ก " * 2000)) <= safety.MAX_REPLY_CHARS + 1


@pytest.mark.parametrize("answer", ["ไม่มีค่ะ", "ไม่อ่อนแรง", "หายใจปกติ", "ไม่มีไข้ ไม่ชา", "มีไข้นิดหน่อยค่ะ", "ชาปลายมือ"])
def test_harmless_danger_answers_are_not_emergencies(answer):
    assert red_flags.detect_answer(answer) is None


@pytest.mark.parametrize(("answer", "yes"), [("มีค่ะ", True), ("ใช่ครับ", True), ("มี ไข้", False), ("ไม่มี", False)])
def test_bare_yes(answer, yes):
    assert safety.is_bare_yes(answer) is yes


@pytest.mark.parametrize("text", ["ขาซ้ายอ่อนแรงค่ะ", "แขนข้างขวาไม่มีแรง", "อ่อนแรงข้างเดียว", "แขนขาอ่อนแรง", "ซีกซ้าย ไม่มีแรง", "ขาทั้งสองข้างอ่อนแรง"])
def test_weakness_with_side_is_stroke(text):
    assert red_flags.detect(text).rule_id == "stroke"


@pytest.mark.parametrize("text", ["แขนขาไม่อ่อนแรง", "ไม่มีแขนขาอ่อนแรง", "ปวดแขนปวดขาทั้งสองข้าง", "เหนื่อยง่าย"])
def test_no_weakness_is_not_stroke(text):
    assert red_flags.detect(text) is None


def test_grounding():
    said = "ปวดหลังตรงเอว 2 อาทิตย์"
    assert safety.is_grounded("2 อาทิตย์", said) and safety.is_grounded("เอว", said)
    for guess in ("ไม่เกี่ยวข้อง", "ไม่ระบุ", "3 อาทิตย์", "", None, "10"):
        assert not safety.is_grounded(guess, said)
