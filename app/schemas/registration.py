"""ตรวจข้อมูลที่ส่งมาจากฟอร์มลงทะเบียน (ตรวจที่ server เสมอ แม้หน้าเว็บตรวจมาแล้ว)"""

import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, field_validator

from app.content.registration import DRINKING, PREFIXES, SMOKING
from app.core.pii import is_valid_citizen_id

Name = Annotated[str, StringConstraints(min_length=1, max_length=100)]
HealthText = Annotated[str, StringConstraints(max_length=1000)]

THAI_TZ = timezone(timedelta(hours=7))  # ไทยไม่มี DST จึงไม่ต้องพึ่งฐานข้อมูล timezone ของเครื่อง
GENERIC_ERROR = "กรุณาตรวจสอบข้อมูลช่องนี้"


def today_th() -> date:
    return datetime.now(THAI_TZ).date()


class RegistrationForm(BaseModel):
    # hide_input_in_errors: ถ้า error หลุดไปใน log จะไม่มีเลขบัตร/ข้อมูลสุขภาพติดไป
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, hide_input_in_errors=True)

    prefix: str
    first_name: Name
    last_name: Name
    sex: Literal["male", "female"]
    citizen_id: str
    birth_date: date

    phone: str
    email: Annotated[str, StringConstraints(max_length=255)] = ""
    province: Name
    weight_kg: Decimal = Field(ge=2, le=400, decimal_places=1)
    height_cm: Decimal = Field(ge=40, le=250, decimal_places=1)

    chronic_diseases: HealthText = ""
    medications: HealthText = ""
    drug_allergies: HealthText = ""
    food_allergies: HealthText = ""
    smoking: str
    drinking: str
    main_concern: HealthText = ""

    consent: bool

    @field_validator("prefix")
    @classmethod
    def check_prefix(cls, v: str) -> str:
        return _one_of(v, PREFIXES)

    @field_validator("smoking")
    @classmethod
    def check_smoking(cls, v: str) -> str:
        return _one_of(v, SMOKING)

    @field_validator("drinking")
    @classmethod
    def check_drinking(cls, v: str) -> str:
        return _one_of(v, DRINKING)

    @field_validator("citizen_id")
    @classmethod
    def check_citizen_id(cls, v: str) -> str:
        v = re.sub(r"[\s-]", "", v)
        if not is_valid_citizen_id(v):
            raise ValueError("เลขบัตรประชาชนไม่ถูกต้อง กรุณาตรวจสอบอีกครั้ง")
        return v

    @field_validator("birth_date")
    @classmethod
    def check_birth_date(cls, v: date) -> date:
        today = today_th()
        if v > today or v.year < today.year - 120:
            raise ValueError("วันเกิดไม่ถูกต้อง")
        return v

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        v = re.sub(r"[\s-]", "", v)
        if not re.fullmatch(r"0[0-9]{8,9}", v):
            raise ValueError("เบอร์โทรต้องเป็นตัวเลข 9–10 หลัก ขึ้นต้นด้วย 0")
        return v

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        if v and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("อีเมลไม่ถูกต้อง (เว้นว่างได้)")
        return v

    @field_validator("consent")
    @classmethod
    def check_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("กรุณากดยอมรับก่อนลงทะเบียน")
        return v


def _one_of(value: str, choices: list[str]) -> str:
    if value not in choices:
        raise ValueError("กรุณาเลือกจากรายการ")
    return value


def field_errors(exc: ValidationError) -> dict[str, str]:
    """แปลง error เป็น {ชื่อช่อง: ข้อความไทย} ให้หน้าเว็บแสดงใต้ช่องนั้น"""
    errors: dict[str, str] = {}
    for err in exc.errors(include_input=False, include_url=False):
        field = str(err["loc"][0]) if err["loc"] else "form"
        message = str(err["ctx"]["error"]) if err["type"] == "value_error" else GENERIC_ERROR
        errors.setdefault(field, message)
    return errors
