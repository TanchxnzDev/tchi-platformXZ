"""นำคลังความรู้ (แกน + สมุนไพร) จากไฟล์ระบบเดิมเข้า PostgreSQL

ใช้:
    python -m uv run python scripts/import_knowledge.py --dry-run   # สร้างรายงานอย่างเดียว ไม่แตะ DB
    python -m uv run python scripts/import_knowledge.py             # รายงาน + import

ไฟล์ที่ใช้ (อยู่นอก Git เพราะ repo เป็น public):
    knowledge/source/axes/*.md, knowledge/source/products/*.md   ← สำเนาจาก D:\\tchi
    knowledge/curation/module_aliases.csv     ← ชื่อสะกดต่างในไฟล์แกน → ผลิตภัณฑ์
    knowledge/curation/product_overrides.csv  ← user เลือกเองว่ากลุ่มซ้ำจะเก็บไฟล์ไหน
    knowledge/curation/product_merges.csv     ← user สั่งรวมชื่อที่ "อาจซ้ำ"
ผลลัพธ์:
    knowledge/reports/knowledge_import_report.md

รันซ้ำได้ (idempotent): ข้อมูลเดิมถูกอัปเดต ไม่สร้างซ้ำ; สมุนไพรที่หายไปจะถูกตั้ง is_active = false
"""

import argparse
import asyncio
import csv
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import delete, update  # noqa: E402
from sqlalchemy.dialects.postgresql import insert  # noqa: E402

from app.core.db import get_engine, get_sessionmaker  # noqa: E402
from app.knowledge.parsers import (  # noqa: E402
    DOMAIN_TH,
    AxisData,
    DuplicateGroup,
    ProductData,
    dedupe_products,
    find_possible_duplicates,
    match_module_line,
    parse_axis_md,
    parse_product_md,
)
from app.models import Axis, AxisProductLink, Domain, Product, SubAxis  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE = ROOT / "knowledge"


def read_csv(path: Path, key: str, value: str) -> dict[str, str]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        return {row[key].strip(): row[value].strip() for row in csv.DictReader(f) if row.get(key)}


@dataclass
class KnowledgeBundle:
    axes: list[AxisData]
    products: list[ProductData]
    duplicates: list[DuplicateGroup]
    possible_duplicates: list[tuple[str, str]]
    skipped_files: list[str]
    links: dict[int, list[str]]  # axis_id → product keys
    unmatched: dict[int, list[str]]  # axis_id → ชื่อที่จับคู่ไม่ได้


def load_bundle(source: Path, curation: Path) -> KnowledgeBundle:
    axes = [parse_axis_md(p.read_text(encoding="utf-8")) for p in sorted(source.glob("axes/*.md"))]
    ids = sorted(a.id for a in axes)
    if ids != list(range(1, 40)):
        raise SystemExit(f"ต้องมีแกน 1–39 ครบ แต่พบ: {ids}")

    merges = read_csv(curation / "product_merges.csv", "from_key", "into_key")
    overrides = read_csv(curation / "product_overrides.csv", "key", "keep_file")
    aliases = read_csv(curation / "module_aliases.csv", "alias", "product_key")

    parsed, skipped = [], []
    for path in sorted(source.glob("products/*.md")):
        product = parse_product_md(path.read_text(encoding="utf-8"), path.name)
        if product is None:
            skipped.append(path.name)
            continue
        product.key = merges.get(product.key, product.key)
        parsed.append(product)

    canonical, duplicates = dedupe_products(parsed, overrides)
    keys = {p.key for p in canonical}

    links: dict[int, list[str]] = {}
    unmatched: dict[int, list[str]] = {}
    for axis in axes:
        found: list[str] = []
        for line in axis.module_lines:
            matched, missing = match_module_line(line, keys, aliases)
            found += [k for k in matched if k not in found]
            if missing:
                unmatched.setdefault(axis.id, []).extend(missing)
        links[axis.id] = found

    return KnowledgeBundle(
        axes=axes,
        products=canonical,
        duplicates=duplicates,
        possible_duplicates=find_possible_duplicates(canonical),
        skipped_files=skipped,
        links=links,
        unmatched=unmatched,
    )


# ---------------------------------------------------------------- รายงาน


def write_report(bundle: KnowledgeBundle, path: Path) -> None:
    by_key = {p.key: p for p in bundle.products}
    domains = sorted({(a.domain_id, a.domain_name_en) for a in bundle.axes})
    missing_domains = sorted(set(range(1, max(d for d, _ in domains) + 1)) - {d for d, _ in domains})
    total_files = len(bundle.products) + sum(len(g.others) for g in bundle.duplicates) + len(bundle.skipped_files)

    out = [
        "# รายงานการนำเข้าคลังความรู้",
        f"สร้างเมื่อ {datetime.now():%Y-%m-%d %H:%M}",
        "",
        "## สรุป",
        f"- โดเมน: {len(domains)} ({', '.join(str(d) for d, _ in domains)})",
        f"- แกน: {len(bundle.axes)} · แกนย่อย: {sum(len(a.sub_axes) for a in bundle.axes)}",
        f"- ไฟล์สมุนไพร: {total_files} → ข้ามไฟล์ไม่มีชื่อ {len(bundle.skipped_files)} → "
        f"**เหลือ {len(bundle.products)} รายการไม่ซ้ำ** (กลุ่มชื่อซ้ำ {len(bundle.duplicates)} กลุ่ม)",
        f"- ความสัมพันธ์แกน ↔ สมุนไพร: {sum(len(v) for v in bundle.links.values())} คู่",
        f"- ชื่อโมดูลในไฟล์แกนที่จับคู่ไม่ได้: {sum(len(v) for v in bundle.unmatched.values())} ครั้ง",
        "",
        "## ⚠️ เรื่องที่ต้องตัดสินใจ",
    ]
    if missing_domains:
        out.append(
            f"- **ไม่มีโดเมน {', '.join(map(str, missing_domains))}** — ไฟล์แกนใช้โดเมน 1–10 และ 12 "
            "(แกน 37–39 อยู่โดเมน 12) แต่ Landing Page เขียนว่า \"10 โดเมน\""
        )
    out += [
        "- **เลขแกนในไฟล์สมุนไพรไม่ตรงกับไฟล์แกน** เช่น ไฟล์สมุนไพรเขียน \"Axis 25 Wound Healing\" "
        "แต่ในไฟล์แกน Wound Healing คือแกน 24 → ระบบใช้ความสัมพันธ์จาก **ไฟล์แกน** เป็นหลัก "
        "ส่วนข้อความ Axis Mapping ของสมุนไพรเก็บไว้ใน `extra.axis_mapping` เพื่ออ้างอิง",
        *[
            f"- **แกน {a.id} ({a.name_en}) ไม่มีสมุนไพรเชื่อมโยง** — ไฟล์แกนไม่มีรายการโมดูล"
            for a in bundle.axes
            if not bundle.links.get(a.id)
        ],
        f"- **ชื่อที่อาจเป็นตัวเดียวกัน {len(bundle.possible_duplicates)} คู่** (ตารางด้านล่าง) — "
        "ถ้าใช่ ให้เพิ่มแถวใน `knowledge/curation/product_merges.csv` แล้วรันใหม่",
        "",
        "## ชื่อที่อาจเป็นตัวเดียวกัน (ยังไม่รวม — รอตัดสิน)",
        "| key A | ชื่อ A | key B | ชื่อ B |",
        "|---|---|---|---|",
    ]
    for a, b in bundle.possible_duplicates:
        out.append(f"| `{a}` | {by_key[a].name} | `{b}` | {by_key[b].name} |")

    out += [
        "",
        "## กลุ่มชื่อซ้ำ (รวมแล้วอัตโนมัติ)",
        "กติกา: เลือกไฟล์ที่ข้อมูลครบที่สุด ถ้าเท่ากันเลือก Product ID น้อยสุด · "
        "ถ้าต้องการเลือกไฟล์อื่น ให้เพิ่มแถวใน `knowledge/curation/product_overrides.csv` (key, keep_file)",
        "",
        "| key | ชื่อ | ไฟล์ที่เลือก (ช่องที่มีข้อมูล) | ไฟล์ที่ไม่ใช้ |",
        "|---|---|---|---|",
    ]
    for g in bundle.duplicates:
        others = "<br>".join(f"{p.source_file} ({p.completeness})" for p in g.others)
        out.append(f"| `{g.key}` | {g.canonical.name} | {g.canonical.source_file} ({g.canonical.completeness}) | {others} |")

    out += ["", "## ไฟล์ที่ข้าม (ไม่มีชื่อผลิตภัณฑ์)", *[f"- {f}" for f in bundle.skipped_files]]

    out += ["", "## ชื่อโมดูลในไฟล์แกนที่จับคู่กับสมุนไพรไม่ได้", "| แกน | ชื่อที่พบ |", "|---|---|"]
    for axis_id, names in sorted(bundle.unmatched.items()):
        out.append(f"| {axis_id} | {', '.join(dict.fromkeys(names))} |")
    out.append("")
    out.append("ถ้าชื่อไหนคือสมุนไพรที่มีอยู่แต่สะกดต่าง ให้เพิ่มใน `knowledge/curation/module_aliases.csv`")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- บันทึกลง DB


async def import_to_db(bundle: KnowledgeBundle) -> dict[str, int]:
    async with get_sessionmaker()() as session, session.begin():
        # โดเมน
        domains = {a.domain_id: a.domain_name_en for a in bundle.axes}
        for domain_id, name_en in domains.items():
            stmt = insert(Domain).values(
                id=domain_id, code=f"DOMAIN_{domain_id}", name_en=name_en, name_th=DOMAIN_TH.get(domain_id)
            )
            await session.execute(
                stmt.on_conflict_do_update(
                    index_elements=[Domain.id],
                    set_={"name_en": stmt.excluded.name_en, "name_th": stmt.excluded.name_th},
                )
            )

        # แกน + แกนย่อย
        for axis in bundle.axes:
            stmt = insert(Axis).values(
                id=axis.id, code=f"AXIS_{axis.id}", domain_id=axis.domain_id, name_en=axis.name_en
            )
            await session.execute(
                stmt.on_conflict_do_update(
                    index_elements=[Axis.id],
                    set_={"domain_id": stmt.excluded.domain_id, "name_en": stmt.excluded.name_en},
                )
            )
        await session.execute(delete(SubAxis))
        session.add_all(
            SubAxis(axis_id=axis.id, code=s["code"], name=s["name"], description=s["description"])
            for axis in bundle.axes
            for s in axis.sub_axes
        )

        # สมุนไพร (code = key ที่ normalize แล้ว → คงที่ แม้เปลี่ยนไฟล์ที่เลือก)
        dup_files = {g.key: [p.source_file for p in g.others] for g in bundle.duplicates}
        for p in bundle.products:
            extra = {**p.extra, "source_id": p.source_id}
            if p.key in dup_files:
                extra["duplicate_files"] = dup_files[p.key]
            values = {
                "code": p.key[:50],
                "name": p.name[:255],
                "category": p.category,
                "ingredients": p.ingredients,
                "mechanism": p.mechanism,
                "bioactive_markers": p.bioactive_markers,
                "extra": extra,
                "source_file": p.source_file,
                "is_active": True,
            }
            stmt = insert(Product).values(**values)
            await session.execute(
                stmt.on_conflict_do_update(
                    index_elements=[Product.code],
                    set_={k: getattr(stmt.excluded, k) for k in values if k != "code"},
                )
            )
        codes = [p.key[:50] for p in bundle.products]
        await session.execute(update(Product).where(Product.code.not_in(codes)).values(is_active=False))

        # ความสัมพันธ์แกน ↔ สมุนไพร
        rows = (await session.execute(Product.__table__.select().with_only_columns(Product.id, Product.code))).all()
        product_id = {code: pid for pid, code in rows}
        await session.execute(delete(AxisProductLink))
        session.add_all(
            AxisProductLink(axis_id=axis_id, product_id=product_id[key[:50]])
            for axis_id, keys in bundle.links.items()
            for key in keys
        )

    return {
        "domains": len(domains),
        "axes": len(bundle.axes),
        "sub_axes": sum(len(a.sub_axes) for a in bundle.axes),
        "products": len(bundle.products),
        "links": sum(len(v) for v in bundle.links.values()),
    }


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, default=KNOWLEDGE / "source")
    parser.add_argument("--curation", type=Path, default=KNOWLEDGE / "curation")
    parser.add_argument("--report", type=Path, default=KNOWLEDGE / "reports" / "knowledge_import_report.md")
    parser.add_argument("--dry-run", action="store_true", help="สร้างรายงานอย่างเดียว ไม่แตะฐานข้อมูล")
    args = parser.parse_args()

    bundle = load_bundle(args.source, args.curation)
    write_report(bundle, args.report)
    print(f"รายงาน: {args.report}")
    if args.dry_run:
        print("dry-run: ไม่ได้บันทึกลงฐานข้อมูล")
        return
    counts = await import_to_db(bundle)
    await get_engine().dispose()
    print("นำเข้าแล้ว:", ", ".join(f"{k}={v}" for k, v in counts.items()))


if __name__ == "__main__":
    asyncio.run(main())
