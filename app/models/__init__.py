"""รวมทุก model ไว้ที่นี่ — Alembic import โมดูลนี้เพื่อให้เห็นทุกตาราง"""

from app.models.ai_job import AiJob
from app.models.assessment import Assessment, AssessmentAxisScore, AssessmentRecommendation
from app.models.base import Base
from app.models.knowledge import Axis, AxisProductLink, Domain, Product, SubAxis
from app.models.logs import AiCallLog, AuditLog
from app.models.messaging import ChatMessage, ScheduledMessage
from app.models.patient import IntakeRecord, LineAccount, Patient
from app.models.staff import StaffSession, StaffUser

__all__ = [
    "AiCallLog",
    "AiJob",
    "Assessment",
    "AssessmentAxisScore",
    "AssessmentRecommendation",
    "AuditLog",
    "Axis",
    "AxisProductLink",
    "Base",
    "ChatMessage",
    "Domain",
    "IntakeRecord",
    "LineAccount",
    "Patient",
    "Product",
    "ScheduledMessage",
    "StaffSession",
    "StaffUser",
    "SubAxis",
]
