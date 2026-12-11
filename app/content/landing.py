"""เนื้อหาของ Landing Page — แยกจาก template เพื่อให้แก้ข้อความได้ที่เดียว

⚠️ ข้อมูลคลินิก (CLINIC) ยังเป็นค่าตัวอย่าง [ใส่วงเล็บเหลี่ยม] รอ user ส่งข้อมูลจริง
⚠️ ถ้อยคำเรื่องสุขภาพ/สมุนไพร ให้คลินิกตรวจก่อนขึ้นจริง (ข้อกำหนดการโฆษณาผลิตภัณฑ์สุขภาพ)
   — ตั้งใจไม่ระบุสรรพคุณหรือชื่อผลิตภัณฑ์ใดๆ บนหน้านี้
"""

CLINIC = {
    "name": "[ชื่อคลินิก]",
    "address": "[ที่อยู่คลินิก]",
    "hours": "[วัน–เวลาทำการ]",
    "phone": "[เบอร์โทรศัพท์]",
}

STATS = [
    {"value": "10", "label": "โดเมนสุขภาพ"},
    {"value": "39", "label": "แกนชีวภาพ"},
    {"value": "LINE", "label": "ใช้งานได้ทันที"},
]

STEPS = [
    {
        "icon": "line",
        "title": "เพิ่มเพื่อน LINE",
        "text": "กดปุ่มเพิ่มเพื่อน ไม่ต้องติดตั้งแอปใหม่ ไม่ต้องจำรหัสผ่าน",
    },
    {
        "icon": "chat",
        "title": "คุยกับน้องฟ้า",
        "text": "ลงทะเบียนและเล่าอาการ การกิน การนอน การขับถ่าย ทีละขั้นตอนง่ายๆ",
    },
    {
        "icon": "chart",
        "title": "รับผลวิเคราะห์ใน LINE",
        "text": "สรุปแกนสุขภาพที่ควรดูแล พร้อมคำแนะนำจากทีมคลินิก และติดตามอาการต่อเนื่อง",
    },
]

# ชื่อโดเมน (en) มาจาก tspi_39_axes_final.json; ชื่อไทยเขียนให้คนทั่วไปเข้าใจ
DOMAINS = [
    {"no": 1, "icon": "shield", "th": "ภูมิคุ้มกันและการอักเสบ", "en": "Immune–Infection Governance"},
    {"no": 2, "icon": "bolt", "th": "เมตาบอลิซึมและพลังงาน", "en": "Metabolic–Energy Core"},
    {"no": 3, "icon": "dna", "th": "พันธุกรรมและการชะลอวัย", "en": "Genomic–Longevity Programming"},
    {"no": 4, "icon": "leaf", "th": "การย่อย ลำไส้ และการขับของเสีย", "en": "Detox–Digestive–Gut Ecosystem"},
    {"no": 5, "icon": "heart", "th": "หลอดเลือดและการไหลเวียน", "en": "Vascular–Circulation"},
    {"no": 6, "icon": "sparkle", "th": "การซ่อมแซมและฟื้นฟู", "en": "Repair–Fibrosis–Regeneration"},
    {"no": 7, "icon": "bone", "th": "กล้ามเนื้อ กระดูก และโครงสร้าง", "en": "Musculoskeletal & Structural"},
    {"no": 8, "icon": "balance", "th": "ระบบฮอร์โมน", "en": "Endocrine Network"},
    {"no": 9, "icon": "moon", "th": "สมอง การนอน และความเครียด", "en": "Neuro–Sleep–Stress"},
    {"no": 10, "icon": "organ", "th": "อวัยวะสำคัญและความเสี่ยงระยะยาว", "en": "Organ Axis + Oncology"},
]

# แนวทางการดูแล — ตั้งใจเขียนเป็นหลักการ ไม่ระบุชื่อผลิตภัณฑ์/สรรพคุณ
APPROACH = [
    {"icon": "search", "title": "ประเมินเป็นระบบ", "text": "มองสุขภาพทั้ง 39 แกน ไม่ใช่ดูแค่อาการเดียว"},
    {"icon": "leaf", "title": "ใช้คลังข้อมูลสมุนไพร", "text": "จับคู่แนวทางการดูแลกับแกนที่ควรดูแลเป็นอันดับแรก"},
    {"icon": "user", "title": "ทีมคลินิกตรวจทาน", "text": "ผลจาก AI เป็นตัวช่วย โดยมีเจ้าหน้าที่คลินิกดูแลต่อ"},
    {"icon": "calendar", "title": "ติดตามต่อเนื่อง", "text": "น้องฟ้าส่งข้อความถามไถ่อาการตามระยะผ่าน LINE"},
]

# ตัวอย่างผลวิเคราะห์ในหน้า mock LINE — ข้อมูลสมมุติทั้งหมด
SAMPLE_RESULT = {
    "primary": [
        {"name": "Gut Barrier & Mucosal Integrity", "score": 9},
        {"name": "Systemic Inflammatory Load", "score": 8},
        {"name": "Neuro–Sleep–Stress", "score": 8},
    ],
    "secondary_count": 3,
    "supporting_count": 3,
}
