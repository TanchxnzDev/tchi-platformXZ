"""อ่านไฟล์คลังความรู้เดิม (Markdown ของระบบ PHP) ให้เป็นข้อมูลที่บันทึกลง DB ได้

ไฟล์เดิมใช้ template เดียวกันทุกไฟล์ เช่น
    *   **ชื่อสามัญ/ชื่อทางการค้า (Product Name):** MERDANA CAPSULE
    ### 1. องค์ประกอบพฤกษเคมี (Botanical Composition)
    <เนื้อหา>
→ ใช้ "ชื่ออังกฤษในวงเล็บ" เป็น key (product_name, botanical_composition, ...)
"""

import re
from dataclasses import dataclass, field

EMPTY_VALUES = {"", "none", "null", "n/a", "-"}

# ชื่อไทยของโดเมน (ชื่ออังกฤษอ่านจากไฟล์แกน)
DOMAIN_TH = {
    1: "ภูมิคุ้มกันและการอักเสบ",
    2: "เมตาบอลิซึมและพลังงาน",
    3: "พันธุกรรมและการชะลอวัย",
    4: "การย่อย ลำไส้ และการขับของเสีย",
    5: "หลอดเลือดและการไหลเวียน",
    6: "การซ่อมแซมและฟื้นฟู",
    7: "กล้ามเนื้อ กระดูก และโครงสร้าง",
    8: "ระบบฮอร์โมน",
    9: "สมอง การนอน และความเครียด",
    10: "อวัยวะสำคัญและความเสี่ยงระยะยาว",
    12: "คุณภาพโปรตีนและความสมบูรณ์ของเซลล์",
}


def clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip().strip("`").strip()
    return None if value.lower() in EMPTY_VALUES else value


def label_key(label: str) -> str:
    """'ชื่อสามัญ/ชื่อทางการค้า (Product Name)' → 'product_name'"""
    m = re.search(r"\(([^()]*)\)\s*$", label.strip())
    text = m.group(1) if m else label
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def parse_fields(text: str) -> dict[str, str | None]:
    """ดึงทุก bullet '**label:** value' และทุกหัวข้อ '### ...' เป็น dict"""
    fields: dict[str, str | None] = {}
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        bullet = re.match(r"^\*\s+\*\*(.+?):\*\*\s*(.*)$", line)
        heading = re.match(r"^###\s+(?:\d+\.\s*)?(.+?)\s*$", line)
        if bullet:
            key, value = label_key(bullet.group(1)), bullet.group(2)
            # ค่าอาจต่อบรรทัดถัดไป (บรรทัดย่อหน้า)
            j = i + 1
            while j < len(lines) and lines[j].startswith((" ", "\t")) and lines[j].strip():
                value += " " + lines[j].strip()
                j += 1
            fields[key] = clean(value)
            i = j
            continue
        if heading:
            key = label_key(heading.group(1))
            body: list[str] = []
            j = i + 1
            while j < len(lines) and not lines[j].startswith(("#", "---")):
                body.append(lines[j])
                j += 1
            fields[key] = clean("\n".join(body))
            i = j
            continue
        i += 1
    return fields


# ---------------------------------------------------------------- แกน (Axis)


@dataclass
class AxisData:
    id: int
    name_en: str
    domain_id: int
    domain_name_en: str
    sub_axes: list[dict[str, str | None]] = field(default_factory=list)
    module_lines: list[str] = field(default_factory=list)


def parse_axis_md(text: str) -> AxisData:
    axis_id = re.search(r"\(Axis ID\):\*\*\s*Axis\s+(\d+)", text)
    name = re.search(r"\(Axis Name\):\*\*\s*(.+)", text)
    domain = re.search(r"\(Domain\):\*\*\s*Domain\s+(\d+)\s*-\s*(.+)", text)
    if not (axis_id and name and domain):
        raise ValueError("ไฟล์แกนไม่มี Axis ID / Axis Name / Domain")

    sub_axes = []
    for m in re.finditer(
        r"^###\s+แกนย่อย\s+\d+([A-Z]):\s*(.+?)\s*\n\*\s+\*\*คำอธิบายกลไก:\*\*\s*(.*)$", text, re.MULTILINE
    ):
        sub_axes.append({"code": m.group(1), "name": m.group(2).strip(), "description": clean(m.group(3))})

    modules: list[str] = []
    section = text.split("(Clinical Contexts)", 1)
    if len(section) == 2:
        for line in section[1].splitlines():
            m = re.match(r"^\*\s+(.+)$", line.strip())
            if m and not m.group(1).startswith("*"):
                modules.append(m.group(1).strip())

    return AxisData(
        id=int(axis_id.group(1)),
        name_en=name.group(1).strip(),
        domain_id=int(domain.group(1)),
        domain_name_en=domain.group(2).strip(),
        sub_axes=sub_axes,
        module_lines=modules,
    )


# ---------------------------------------------------------- สมุนไพร (Product)

# คำที่ไม่ช่วยแยกผลิตภัณฑ์ (ตัดออกตอนเทียบชื่อ)
NOISE_WORDS = r"\b(capsules?|caps|mixture|brand|medicine|tablets?|ya)\b"

PRODUCT_MAIN_FIELDS = {
    "product_id": "source_id",
    "product_name": "name",
    "health_category": "category",
    "botanical_composition": "ingredients",
    "mechanistic_function": "mechanism",
    "key_bioactive_markers_lc_ms": "bioactive_markers",
}


def normalize_name(name: str) -> str:
    """ชื่อสำหรับเทียบ: ตัวเล็ก, ตัดคำทั่วไป, เหลือแต่ a-z 0-9 ก-๙
    'IM-1 BETAGLUCAN' → 'im1betaglucan', 'YA KS CAPSULE' → 'ks'"""
    text = name.lower().replace("no.", "no")
    text = re.sub(NOISE_WORDS, " ", text)
    text = re.sub(r"\([^)]*\)", " ", text)  # ตัดคำอธิบายในวงเล็บ
    return re.sub(r"[^a-z0-9ก-๙]", "", text)


@dataclass
class ProductData:
    source_file: str
    source_id: str | None
    name: str
    key: str
    category: str | None
    ingredients: str | None
    mechanism: str | None
    bioactive_markers: str | None
    extra: dict[str, str | None]

    @property
    def completeness(self) -> int:
        """จำนวนช่องที่มีข้อมูล — ใช้เลือกตัวหลักเมื่อชื่อซ้ำ"""
        main = [self.category, self.ingredients, self.mechanism, self.bioactive_markers]
        return sum(v is not None for v in main) + sum(v is not None for v in self.extra.values())


def parse_product_md(text: str, source_file: str) -> ProductData | None:
    """คืน None ถ้าไฟล์ไม่มีชื่อผลิตภัณฑ์ (เช่น N/A)"""
    fields = parse_fields(text)
    name = fields.get("product_name")
    if not name:
        return None
    main = {target: fields.pop(src, None) for src, target in PRODUCT_MAIN_FIELDS.items()}
    return ProductData(
        source_file=source_file,
        source_id=main["source_id"],
        name=name,
        key=normalize_name(name),
        category=main["category"],
        ingredients=main["ingredients"],
        mechanism=main["mechanism"],
        bioactive_markers=main["bioactive_markers"],
        extra={k: v for k, v in fields.items() if v is not None},
    )


@dataclass
class DuplicateGroup:
    key: str
    canonical: ProductData
    others: list[ProductData]


def source_id_sort_key(p: ProductData) -> tuple[int, str]:
    sid = p.source_id or ""
    return (int(sid), sid) if sid.isdigit() else (10**9, sid)


def dedupe_products(
    products: list[ProductData], overrides: dict[str, str] | None = None
) -> tuple[list[ProductData], list[DuplicateGroup]]:
    """รวมผลิตภัณฑ์ชื่อเดียวกัน

    กติกาเลือกตัวหลัก: ข้อมูลครบที่สุด → ถ้าเท่ากัน เลือก Product ID น้อยสุด
    overrides: {key: ชื่อไฟล์ที่ต้องการเก็บ} — ให้ user กำหนดเองได้
    """
    overrides = overrides or {}
    groups: dict[str, list[ProductData]] = {}
    for p in products:
        groups.setdefault(p.key, []).append(p)

    canonical: list[ProductData] = []
    duplicates: list[DuplicateGroup] = []
    for key, items in sorted(groups.items()):
        chosen = next((p for p in items if p.source_file == overrides.get(key)), None)
        if chosen is None:
            chosen = sorted(items, key=lambda p: (-p.completeness, source_id_sort_key(p)))[0]
        canonical.append(chosen)
        if len(items) > 1:
            duplicates.append(DuplicateGroup(key, chosen, [p for p in items if p is not chosen]))
    return canonical, duplicates


def find_possible_duplicates(products: list[ProductData], threshold: float = 0.85) -> list[tuple[str, str]]:
    """คู่ชื่อที่ "อาจเป็นตัวเดียวกัน" แต่สะกดต่าง (ไม่รวมอัตโนมัติ — ให้ user ตัดสิน)"""
    from difflib import SequenceMatcher

    pairs = []
    keys = sorted(p.key for p in products)
    for i, a in enumerate(keys):
        for b in keys[i + 1 :]:
            close = SequenceMatcher(None, a, b).ratio() >= threshold
            prefix = min(len(a), len(b)) >= 5 and (a.startswith(b) or b.startswith(a))
            if close or prefix:
                pairs.append((a, b))
    return pairs


# ------------------------------------------------- จับคู่ชื่อโมดูลในไฟล์แกน → ผลิตภัณฑ์


def match_module(token: str, product_keys: set[str], aliases: dict[str, str] | None = None) -> str | None:
    """ชื่อโมดูลในไฟล์แกน (เช่น 'Im1', 'beta x') → key ของผลิตภัณฑ์
    0) ชื่อสะกดต่าง ที่กำหนดไว้ใน aliases  1) ตรงกันทั้งคำ
    2) ขึ้นต้นด้วยคำนี้ และมีผลิตภัณฑ์เดียวที่ตรง (กันจับผิดตัว)"""
    key = normalize_name(token)
    if not key:
        return None
    if aliases and aliases.get(key) in product_keys:
        return aliases[key]
    if key in product_keys:
        return key
    if len(key) >= 3:
        candidates = [k for k in product_keys if k.startswith(key)]
        if len(candidates) == 1:
            return candidates[0]
    return None


def match_module_line(
    line: str, product_keys: set[str], aliases: dict[str, str] | None = None
) -> tuple[list[str], list[str]]:
    """บรรทัดหนึ่งอาจมีหลายชื่อ เช่น 'kerra Minoza KS Im1 IM5 IM6'
    คืน (key ที่จับคู่ได้, คำที่จับคู่ไม่ได้)"""
    whole = match_module(line, product_keys, aliases)
    if whole:
        return [whole], []
    matched, unmatched = [], []
    for token in re.split(r"[,/;]+|\s+", line):
        if not token.strip():
            continue
        found = match_module(token, product_keys, aliases)
        (matched if found else unmatched).append(found or token)
    if not matched:
        return [], [line]
    return matched, unmatched
