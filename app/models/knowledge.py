"""คลังความรู้ TSPI: 10 โดเมน → 39 แกน → แกนย่อย, และโมดูลสมุนไพร

id ของโดเมน/แกนเป็นเลขที่กำหนดเอง (1–10, 1–39) ตรงกับเอกสารเดิม ไม่ใช้เลขรันอัตโนมัติ
"""

from typing import Any

from sqlalchemy import BigInteger, Boolean, ForeignKey, SmallInteger, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Domain(Base):
    __tablename__ = "domains"

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    code: Mapped[str] = mapped_column(String(20), unique=True)  # DOMAIN_1
    name_en: Mapped[str] = mapped_column(String(255))
    name_th: Mapped[str | None] = mapped_column(String(255))

    axes: Mapped[list["Axis"]] = relationship(back_populates="domain", order_by="Axis.id")


class Axis(Base):
    __tablename__ = "axes"

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    code: Mapped[str] = mapped_column(String(20), unique=True)  # AXIS_1
    domain_id: Mapped[int] = mapped_column(ForeignKey("domains.id"), index=True)
    name_en: Mapped[str] = mapped_column(String(255))
    name_th: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)

    domain: Mapped[Domain] = relationship(back_populates="axes")
    sub_axes: Mapped[list["SubAxis"]] = relationship(back_populates="axis", order_by="SubAxis.code")


class SubAxis(Base):
    __tablename__ = "sub_axes"
    __table_args__ = (UniqueConstraint("axis_id", "code", name="uq_sub_axes_axis_code"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    axis_id: Mapped[int] = mapped_column(ForeignKey("axes.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(5))  # A, B, C
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)

    axis: Mapped[Axis] = relationship(back_populates="sub_axes")


class Product(TimestampMixin, Base):
    """โมดูลสมุนไพร/ผลิตภัณฑ์ (ล้างรายการซ้ำตอน import ใน Phase 3)"""

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    category: Mapped[str | None] = mapped_column(String(255))
    ingredients: Mapped[str | None] = mapped_column(Text)
    mechanism: Mapped[str | None] = mapped_column(Text)
    bioactive_markers: Mapped[str | None] = mapped_column(Text)
    # ข้อมูลอื่นจากไฟล์ต้นฉบับที่ยังไม่มีคอลัมน์เฉพาะ
    extra: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    source_file: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class AxisProductLink(Base):
    """แกน ↔ สมุนไพร (แทน suggested_modules ที่เป็นชื่อสตริงไม่สม่ำเสมอ)"""

    __tablename__ = "axis_product_links"

    axis_id: Mapped[int] = mapped_column(ForeignKey("axes.id", ondelete="CASCADE"), primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    note: Mapped[str | None] = mapped_column(Text)
