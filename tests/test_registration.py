"""ทดสอบการลงทะเบียน (Phase 6) — ข้อมูลสมมุติทั้งหมด ไม่เรียก LINE จริง"""

import asyncio

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.core.config import get_settings
from app.core.db import get_sessionmaker
from app.core.pii import citizen_id_hmac, decrypt_citizen_id, is_valid_citizen_id
from app.line.liff import InvalidIdToken, LiffUnavailable, LiffUser, verify_id_token
from app.main import app
from app.models import AuditLog, IntakeRecord, LineAccount, Patient
from app.routers.register import get_verifier

USER = "U" + "b" * 32


def citizen_id(first12: str) -> str:
    """เติมเลขตรวจสอบให้เลขสมมุติ"""
    return next(first12 + str(d) for d in range(10) if is_valid_citizen_id(first12 + str(d)))


ID_A = citizen_id("110000000001")


def form(**changes) -> dict:
    return {
        "prefix": "คุณ", "first_name": " ทดสอบ ", "last_name": "ระบบ", "sex": "female",
        "citizen_id": ID_A, "birth_date": "1960-02-29",
        "phone": "081-234-5678", "email": "", "province": "เชียงใหม่", "weight_kg": "55.5", "height_cm": "160",
        "chronic_diseases": "ความดัน", "medications": "", "drug_allergies": "", "food_allergies": "",
        "smoking": "ไม่สูบ", "drinking": "ไม่ดื่ม", "main_concern": "นอนไม่หลับ", "consent": True, **changes,
    }


async def fake_verifier(token: str) -> LiffUser:
    """token ปลอมในรูป ok:<line user id>"""
    if not token.startswith("ok:"):
        raise InvalidIdToken("bad")
    return LiffUser(token[3:], "คุณทดสอบ")


async def reset_db():
    async with get_sessionmaker()() as db, db.begin():
        await db.execute(text("TRUNCATE patients, line_accounts, intake_records, audit_logs RESTART IDENTITY CASCADE"))


async def fetch(model):
    async with get_sessionmaker()() as db:
        return list((await db.execute(select(model).order_by(model.id))).scalars())


@pytest.fixture
def client(db_client):
    db_client.portal.call(reset_db)
    app.dependency_overrides[get_verifier] = lambda: fake_verifier
    yield db_client
    app.dependency_overrides.pop(get_verifier, None)


def rows(client, model):
    return client.portal.call(fetch, model)


def submit(client, user=USER, token=None, **changes):
    return client.post("/register/submit", json={"id_token": token or f"ok:{user}", "form": form(**changes)})


def is_registered(client, user=USER) -> bool:
    return client.post("/register/status", json={"id_token": f"ok:{user}"}).json()["registered"]


# ---------------------------------------------------------------- ลงทะเบียน


def test_register_creates_patient_and_links_line(client):
    assert is_registered(client) is False
    assert submit(client).json() == {"status": "registered"}
    assert is_registered(client) is True

    [patient] = rows(client, Patient)
    assert (patient.first_name, patient.phone, patient.birth_date.isoformat()) == ("ทดสอบ", "0812345678", "1960-02-29")
    assert patient.consent_accepted_at is not None and patient.consent_version
    [account] = rows(client, LineAccount)
    assert account.patient_id == patient.id and account.is_following is False
    [intake] = rows(client, IntakeRecord)
    assert intake.data["chronic_diseases"] == "ความดัน" and "citizen_id" not in intake.data
    assert [a.action for a in rows(client, AuditLog)] == ["patient_registered"]


def test_citizen_id_is_never_stored_in_plain_text(client):
    submit(client)
    [patient] = rows(client, Patient)
    assert ID_A.encode() not in patient.citizen_id_encrypted
    assert patient.citizen_id_hmac == citizen_id_hmac(ID_A) != ID_A
    assert decrypt_citizen_id(patient.citizen_id_encrypted) == ID_A


def test_submitting_twice_creates_one_patient(client):
    submit(client)
    assert submit(client).json() == {"status": "already_registered"}
    assert len(rows(client, Patient)) == 1


def test_simultaneous_submits_create_one_patient(client):
    async def both():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="https://testserver") as c:
            body = {"id_token": f"ok:{USER}", "form": form()}
            return await asyncio.gather(*(c.post("/register/submit", json=body) for _ in range(2)))

    statuses = sorted(r.json()["status"] for r in client.portal.call(both))
    assert statuses == ["already_registered", "registered"]
    assert len(rows(client, Patient)) == 1


def test_knowing_someones_citizen_id_does_not_give_access(client):
    submit(client)
    other = "U" + "c" * 32
    res = submit(client, user=other)
    assert res.status_code == 409
    assert "ทดสอบ" not in res.text
    assert is_registered(client, other) is False
    assert len(rows(client, Patient)) == 1
    assert rows(client, AuditLog)[-1].action == "registration_citizen_id_taken"


def test_forged_token_is_rejected(client):
    assert submit(client, token="forged").status_code == 401
    assert rows(client, Patient) == [] and rows(client, LineAccount) == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("citizen_id", ID_A[:-1] + str((int(ID_A[-1]) + 1) % 10)),
        ("citizen_id", "123"),
        ("birth_date", "2999-01-01"),
        ("birth_date", "2023-02-31"),
        ("phone", "12345"),
        ("email", "not-an-email"),
        ("prefix", "<script>"),
        ("weight_kg", "NaN"),
        ("height_cm", "999"),
        ("first_name", "   "),
        ("consent", False),
    ],
)
def test_bad_values_point_to_the_field(client, field, value):
    res = submit(client, **{field: value})
    assert res.status_code == 422
    assert list(res.json()["errors"]) == [field]
    assert rows(client, Patient) == []


# ---------------------------------------------------------------- หน้าเว็บ + การตรวจ token (ไม่ใช้ DB)


def test_page_allows_only_line_domains():
    web = TestClient(app)
    res = web.get("/register")
    assert res.status_code == 200
    assert 'data-liff-id="1234567890-testtest"' in res.text
    assert 'style="' not in res.text
    assert "https://static.line-scdn.net" in res.headers["content-security-policy"]
    assert res.headers["cache-control"] == "no-store"
    assert "line-scdn" not in web.get("/").headers["content-security-policy"]  # หน้าอื่นยังเข้มเหมือนเดิม


def test_page_closed_when_not_configured(monkeypatch):
    monkeypatch.setattr(get_settings(), "liff_id", None)
    res = TestClient(app).get("/register")
    assert res.status_code == 503
    assert "<form" not in res.text


def verify(handler):
    return asyncio.run(verify_id_token("tok", transport=httpx.MockTransport(handler)))


def test_verify_id_token_accepts_line_answer():
    claims = {"iss": "https://access.line.me", "aud": "1234567890", "sub": USER, "name": "ฟ้า"}

    def line(request):
        assert b"client_id=1234567890" in request.content
        return httpx.Response(200, json=claims)

    assert verify(line) == LiffUser(USER, "ฟ้า", None)
    with pytest.raises(InvalidIdToken):
        verify(lambda r: httpx.Response(200, json={**claims, "aud": "other-app"}))


def test_verify_id_token_errors():
    with pytest.raises(InvalidIdToken):
        verify(lambda r: httpx.Response(400, json={"error": "invalid_request"}))
    with pytest.raises(LiffUnavailable):
        verify(lambda r: httpx.Response(500))
