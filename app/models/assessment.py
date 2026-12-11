"""ผลวิเคราะห์สุขภาพ 39 แกน

เดิมเก็บเป็นก้อน JSON (primary_axes_data ฯลฯ) → ทำสถิติ/กราฟยาก
ใหม่: 1 การประเมิน = 1 แถวใน assessments + คะแนนแยกรายแกนใน assessment_axis_scores
"""

import enum
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, str_enum


class AssessmentStatus(enum.StrEnum):
    DRAFT = "draft"        # AI วิเคราะห์เสร็จ รอเจ้าหน้าที่ตรวจ
    REVIEWED = "reviewed"  # เจ้าหน้าที่ตรวจแล้ว
    SENT = "sent"          # ส่งผลให้คนไข้ทาง LINE แล้ว
    FAILED = "failed"      # AI ตอบผิดรูปแบบ/ผิดพลาด


class AxisTier(enum.StrEnum):
    PRIMARY = "primary"        # แกนหลัก (คะแนน 8–10)
    SECONDARY = "secondary"    # แกนรอง (5–7)
    SUPPORTING = "supporting"  # แกนสนับสนุน (2–4)


class Assessment(TimestampMixin, Base):
    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    intake_record_id: Mapped[int | None] = mapped_column(ForeignKey("intake_records.id", ondelete="SET NULL"))
    status: Mapped[AssessmentStatus] = mapped_column(
        str_enum(AssessmentStatus, "assessment_status"),
        default=AssessmentStatus.DRAFT,
        server_default=AssessmentStatus.DRAFT.value,
    )

    # ที่มาของผล — ไว้เทียบคุณภาพเมื่อเปลี่ยน model/prompt
    ai_provider: Mapped[str | None] = mapped_column(String(30))
    ai_model: Mapped[str | None] = mapped_column(String(100))
    prompt_version: Mapped[str | None] = mapped_column(String(30))
    ai_raw_response: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    summary: Mapped[str | None] = mapped_column(Text)
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("staff_users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    axis_scores: Mapped[list["AssessmentAxisScore"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )
    recommendations: Mapped[list["AssessmentRecommendation"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )


class AssessmentAxisScore(Base):
    __tablename__ = "assessment_axis_scores"
    __table_args__ = (
        UniqueConstraint("assessment_id", "axis_id", name="uq_assessment_axis_scores_assessment_axis"),
        CheckConstraint("score BETWEEN 0 AND 10", name="score_range"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"))
    axis_id: Mapped[int] = mapped_column(ForeignKey("axes.id"), index=True)
    score: Mapped[int] = mapped_column(SmallInteger)
    tier: Mapped[AxisTier | None] = mapped_column(str_enum(AxisTier, "axis_tier"))
    rationale: Mapped[str | None] = mapped_column(Text)

    assessment: Mapped[Assessment] = relationship(back_populates="axis_scores")


class AssessmentRecommendation(Base):
    __tablename__ = "assessment_recommendations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"))
    axis_id: Mapped[int | None] = mapped_column(ForeignKey("axes.id"))
    note: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    assessment: Mapped[Assessment] = relationship(back_populates="recommendations")
