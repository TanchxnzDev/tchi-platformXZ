"""บันทึกการลงทะเบียนคนไข้ (ไม่ผูกกับ HTTP)"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.content.registration import CONSENT_VERSION
from app.core.pii import citizen_id_hmac, encrypt_citizen_id
from app.line.liff import LiffUser
from app.models import AuditLog, IntakeRecord, LineAccount, Patient
from app.models.logs import ActorType
from app.models.patient import IntakeSource, Sex
from app.schemas.registration import RegistrationForm
from app.services.auth import ClientInfo

HEALTH_FIELDS = {
    "chronic_diseases", "medications", "drug_allergies", "food_allergies", "smoking", "drinking", "main_concern",
}


class AlreadyRegistered(Exception):
    """บัญชี LINE นี้ลงทะเบียนแล้ว"""


class CitizenIdTaken(Exception):
    """เลขบัตรนี้มีในระบบแล้ว แต่เป็นของบัญชี LINE อื่น"""


async def find_registered_patient(db: AsyncSession, line_user_id: str) -> Patient | None:
    stmt = select(Patient).join(LineAccount).where(LineAccount.line_user_id == line_user_id)
    return (await db.execute(stmt)).scalar_one_or_none()


async def register_patient(db: AsyncSession, user: LiffUser, form: RegistrationForm, client: ClientInfo) -> Patient:
    """สร้างคนไข้ + ซักประวัติเบื้องต้น + ผูกบัญชี LINE (commit ครั้งเดียว: สำเร็จทั้งหมดหรือไม่เกิดอะไรเลย)"""
    account = await _lock_account(db, user)
    if account.patient_id is not None:
        raise AlreadyRegistered

    id_hmac = citizen_id_hmac(form.citizen_id)
    taken = (await db.execute(select(Patient.id).where(Patient.citizen_id_hmac == id_hmac))).scalar_one_or_none()
    if taken is not None:
        # ห้ามผูกให้อัตโนมัติ: แค่รู้เลขบัตรคนอื่นไม่พอจะเข้าถึงประวัติสุขภาพของเขา → ให้เจ้าหน้าที่ตรวจ
        db.add(_audit("registration_citizen_id_taken", taken, account.id, client))
        await db.commit()
        raise CitizenIdTaken

    patient = Patient(
        citizen_id_encrypted=encrypt_citizen_id(form.citizen_id),
        citizen_id_hmac=id_hmac,
        prefix=form.prefix,
        first_name=form.first_name,
        last_name=form.last_name,
        sex=Sex(form.sex),
        birth_date=form.birth_date,
        phone=form.phone,
        email=form.email or None,
        weight_kg=form.weight_kg,
        height_cm=form.height_cm,
        extra={"province": form.province},
        consent_accepted_at=datetime.now(UTC),
        consent_version=CONSENT_VERSION,
    )
    db.add(patient)
    try:
        await db.flush()
    except IntegrityError:
        # 2 บัญชีส่งเลขบัตรเดียวกันพร้อมกัน → unique ใน DB เป็นด่านสุดท้าย
        await db.rollback()
        raise CitizenIdTaken from None

    db.add(IntakeRecord(patient_id=patient.id, source=IntakeSource.FORM, data=form.model_dump(include=HEALTH_FIELDS)))
    account.patient_id = patient.id
    db.add(_audit("patient_registered", patient.id, account.id, client))
    await db.commit()
    return patient


async def _lock_account(db: AsyncSession, user: LiffUser) -> LineAccount:
    # เปิดฟอร์มได้โดยยังไม่เพิ่มเพื่อน → บัญชีใหม่เริ่มที่ is_following=False จนกว่าจะมี event follow
    await db.execute(
        insert(LineAccount)
        .values(
            line_user_id=user.line_user_id,
            display_name=user.display_name,
            picture_url=user.picture_url,
            is_following=False,
        )
        .on_conflict_do_nothing(index_elements=[LineAccount.line_user_id])
    )
    # FOR UPDATE: กดส่งซ้ำ 2 ครั้งพร้อมกัน ครั้งที่สองต้องรอ แล้วจะเห็นว่าลงทะเบียนแล้ว
    stmt = select(LineAccount).where(LineAccount.line_user_id == user.line_user_id).with_for_update()
    return (await db.execute(stmt)).scalar_one()


def _audit(action: str, patient_id: int, line_account_id: int, client: ClientInfo) -> AuditLog:
    return AuditLog(
        actor_type=ActorType.PATIENT,
        actor_id=line_account_id,
        action=action,
        target_type="patient",
        target_id=patient_id,
        ip_address=client.ip,
        user_agent=(client.user_agent or "")[:500] or None,
    )
