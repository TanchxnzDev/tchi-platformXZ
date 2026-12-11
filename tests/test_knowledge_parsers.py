"""ทดสอบตัวอ่านคลังความรู้ (Phase 3) — ใช้ข้อมูลตัวอย่างสมมุติ ไม่ใช้ข้อมูลจริงของคลินิก"""

from app.knowledge.parsers import (
    dedupe_products,
    find_possible_duplicates,
    match_module,
    match_module_line,
    normalize_name,
    parse_axis_md,
    parse_product_md,
)

AXIS_MD = """# 🩺 TSPI Biological Axis: Axis 7 - Test Axis

## 📊 ข้อมูลทั่วไปของแกน
*   **หมายเลขแกน (Axis ID):** Axis 7
*   **ชื่อแกน (Axis Name):** Test Axis
*   **โดเมนหลัก (Domain):** Domain 2 - Metabolic–Energy Core

---

## 🧬 แกนย่อย (Sub-Axes) และคำอธิบายกลไก
### แกนย่อย 7A: First Sub
*   **คำอธิบายกลไก:** desc A

### แกนย่อย 7B: Second Sub
*   **คำอธิบายกลไก:** None

---

## 🛠️ โมดูลและกฎทางคลินิกอ้างอิง (Clinical Contexts)
### รายการโมดูลการประเมิน:
*   Alpha
*   beta x
*   Alpha Gamma1
"""

PRODUCT_MD = """# 🌿 TSPI Clinical Herb Module: 5 - ALPHA CAPSULE

## 📋 ข้อมูลระบุตัวตน (Identification)
*   **รหัสสมุนไพร/ตำรับ (Product ID):** 5
*   **รหัสไฟโตคอร์ (PhytoCore Code):** Test Module
*   **ชื่อสามัญ/ชื่อทางการค้า (Product Name):** ALPHA CAPSULE
*   **หมวดหมู่สุขภาพ (Health Category):** None

---

## 🔬 กลไกการออกฤทธิ์ทางชีววิทยา (Mechanistic Activity)
### 1. องค์ประกอบพฤกษเคมี (Botanical Composition)
Herb A, Herb B

### 3. สารบ่งชี้ชีวภาพหลัก (Key Bioactive Markers LC-MS)
`Marker X`

---

## 🎯 แผนที่การเชื่อมโยงระบบชีวภาพ (TSPI Bio-Axis Mapping)
*   **แกนชีววิทยาที่เกี่ยวข้อง (Axis Mapping):**
    Primary Axes Axis 2 Something
"""


def make_product(name: str, pid: str, ingredients: str | None = "x"):
    md = PRODUCT_MD.replace("ALPHA CAPSULE", name).replace("(Product ID):** 5", f"(Product ID):** {pid}")
    if ingredients is None:
        md = md.replace("Herb A, Herb B", "None")
    return parse_product_md(md, f"product_{pid}.md")


def test_parse_axis():
    axis = parse_axis_md(AXIS_MD)
    assert (axis.id, axis.name_en, axis.domain_id) == (7, "Test Axis", 2)
    assert [s["code"] for s in axis.sub_axes] == ["A", "B"]
    assert axis.sub_axes[1]["description"] is None  # "None" → ว่าง
    assert axis.module_lines == ["Alpha", "beta x", "Alpha Gamma1"]


def test_parse_product_fields():
    p = make_product("ALPHA CAPSULE", "5")
    assert p.name == "ALPHA CAPSULE" and p.key == "alpha" and p.source_id == "5"
    assert p.category is None
    assert p.ingredients == "Herb A, Herb B"
    assert p.bioactive_markers == "Marker X"  # ตัด ` ออก
    assert p.extra["phytocore_code"] == "Test Module"
    assert p.extra["axis_mapping"] == "Primary Axes Axis 2 Something"  # ค่าต่อบรรทัดถัดไป


def test_product_without_name_is_skipped():
    assert parse_product_md(PRODUCT_MD.replace("ALPHA CAPSULE\n", "N/A\n"), "x.md") is None


def test_normalize_name():
    assert normalize_name("IM-1 BETAGLUCAN") == "im1betaglucan"
    assert normalize_name("YA KS CAPSULE") == "ks"
    assert normalize_name("YA VETCHAKORN NO.6 (Medicine Vejakorn Number 6)") == "vetchakornno6"


def test_dedupe_prefers_most_complete_then_lowest_id():
    full_late = make_product("Alpha", "30")
    sparse_early = make_product("ALPHA CAPSULE", "2", ingredients=None)
    full_early = make_product("alpha", "10")
    canonical, groups = dedupe_products([full_late, sparse_early, full_early])
    assert len(canonical) == 1 and canonical[0].source_id == "10"
    assert {p.source_id for p in groups[0].others} == {"30", "2"}


def test_dedupe_override():
    a, b = make_product("Alpha", "1"), make_product("Alpha", "2")
    canonical, _ = dedupe_products([a, b], overrides={"alpha": "product_2.md"})
    assert canonical[0].source_id == "2"


def test_match_module():
    keys = {"alpha", "betax", "gamma1herbal", "beta1", "beta2"}
    assert match_module("beta x", keys) == "betax"
    assert match_module("Gamma1", keys) == "gamma1herbal"  # ขึ้นต้นตรง และมีตัวเดียว
    assert match_module("beta", keys) is None  # ขึ้นต้นตรงหลายตัว → ไม่เดา
    assert match_module("alfa", keys, aliases={"alfa": "alpha"}) == "alpha"


def test_match_module_line_splits_multiple_names():
    keys = {"alpha", "gamma1"}
    matched, unmatched = match_module_line("Alpha Gamma1 Unknownherb", keys)
    assert matched == ["alpha", "gamma1"] and unmatched == ["Unknownherb"]


def test_possible_duplicates():
    products = [make_product("Cathartic", "1"), make_product("Catharic", "2"), make_product("Zeta", "3")]
    assert find_possible_duplicates(products) == [("catharic", "cathartic")]
