"""น้องฟ้าตอบแชทผ่านคิว AI (Phase 7) — worker และ LINE เป็นตัวปลอม ไม่เรียกโมเดลจริง"""

import json
from datetime import timedelta

import pytest
from pydantic import SecretStr
from sqlalchemy import select, text, update

from app.ai import prompts
from app.core.config import get_settings
from app.core.db import get_sessionmaker
from app.main import app
from app.models import AiCallLog, AiJob, ChatMessage, IntakeRecord, LineAccount, Patient
from app.routers.line_webhook import optional_line_client
from app.services import ai_jobs
from tests.test_line_webhook import FakeLine, event, post

TOKEN = "t" * 40
AUTH = {"Authorization": f"Bearer {TOKEN}"}


class Line(FakeLine):
    def __init__(self):
        super().__init__()
        self.pushes = []

    async def push(self, to, messages):
        self.pushes.append((to, messages))
        return {}

    async def show_loading(self, user_id, seconds=30):
        pass

    @property
    def last(self) -> str:
        return self.replies[-1][1][-1]["text"]


async def reset_db():
    async with get_sessionmaker()() as db, db.begin():
        await db.execute(
            text("TRUNCATE chat_messages, line_accounts, patients, intake_records, ai_jobs, ai_call_logs RESTART IDENTITY CASCADE")
        )


async def execute(stmt):
    async with get_sessionmaker()() as db, db.begin():
        result = await db.execute(stmt)
        return list(result.scalars()) if stmt.is_select else None


async def run_sweep(line):
    async with get_sessionmaker()() as db:
        await ai_jobs.sweep(db, line)
        await db.commit()


@pytest.fixture
def line():
    return Line()


@pytest.fixture
def client(db_client, line, monkeypatch):
    db_client.portal.call(reset_db)
    settings = get_settings()
    monkeypatch.setattr(settings, "ai_chat_mode", "on")
    monkeypatch.setattr(settings, "ai_worker_token", SecretStr(TOKEN))
    monkeypatch.setattr(ai_jobs, "_last_seen", None)
    app.dependency_overrides[optional_line_client] = lambda: line
    ai_jobs.worker_seen()
    yield db_client
    app.dependency_overrides.pop(optional_line_client, None)


_message_no = iter(range(1, 10_000))


def say(client, content, **message):
    n = next(_message_no)
    msg = {"id": f"ai-{n}", "type": "text", "text": content, **message}
    assert post(client, [event("message", replyToken=f"rt-{n}", message=msg)]).status_code == 200


def claim(client):
    res = client.post("/ai-worker/claim", json={"worker_id": "w1"}, headers=AUTH)
    assert res.status_code in (200, 204)
    return res.json() if res.status_code == 200 else None


def answer(client, job, content=None, worker="w1", **kw):
    body = {"worker_id": worker, "content": content, "model": "fake", "latency_ms": 5, **kw}
    return client.post(f"/ai-worker/jobs/{job['job_id']}/result", json=body, headers=AUTH)


def rows(client, model):
    return client.portal.call(execute, select(model).order_by(model.id))


# ---------------------------------------------------------------- เส้นทางปกติ


def test_message_is_answered_by_worker(client, line):
    say(client, "นอนไม่หลับเลยค่ะ โทร 0812345678")
    assert line.replies == []
    job = claim(client)
    assert job["messages"][0]["role"] == "system"
    assert job["messages"][-1] == {"role": "user", "content": "นอนไม่หลับเลยค่ะ โทร [เบอร์โทร]"}

    assert answer(client, job, "เป็นมานานแค่ไหนแล้วคะ").status_code == 200
    token, sent = line.replies[0]
    assert token.startswith("rt-")
    assert [m["text"] for m in sent] == [prompts.DISCLOSURE, "เป็นมานานแค่ไหนแล้วคะ"]  # ครั้งแรกบอกว่าเป็น AI
    assert [m.sender.value for m in rows(client, ChatMessage)] == ["patient", "system", "ai"]
    assert rows(client, AiCallLog)[0].model == "fake"
    [saved] = rows(client, AiJob)
    assert saved.status.value == "done" and saved.reply_token is None

    say(client, "2 สัปดาห์ค่ะ")
    answer(client, claim(client), "รับทราบค่ะ")
    assert [m["text"] for m in line.replies[1][1]] == ["รับทราบค่ะ"]  # ไม่บอกซ้ำ


def test_rapid_messages_get_one_answer(client, line):
    say(client, "ปวดเข่า")
    say(client, "ข้างขวา")
    job = claim(client)
    assert job["messages"][-1]["content"] == "ปวดเข่า\nข้างขวา"
    assert claim(client) is None

    say(client, "เจ็บตอนขึ้นบันได")  # พิมพ์เพิ่มระหว่าง AI คิด → ทิ้งคำตอบเก่า รอคำตอบรวม
    answer(client, job, "ปวดมานานไหมคะ")
    assert line.replies == []
    answer(client, claim(client), "ปวดมานานไหมคะ")
    assert len(line.replies) == 1


def test_intake_runs_to_summary(client, line):
    say(client, "ปรึกษาอาการ")
    assert line.last == prompts.INTAKE_OPENING
    for i in range(4):
        say(client, f"คำตอบ {i}")
        job = claim(client)
        assert job["format"] and job["messages"][1]["role"] == "assistant"
        # AI บอกว่าครบตั้งแต่แรก → ระบบไม่เชื่อจนกว่าจะคุยครบขั้นต่ำ
        answer(client, job, json.dumps({"reply": f"คำถาม {i}", "done": True}))
    assert line.last == prompts.INTAKE_CLOSING
    assert rows(client, LineAccount)[0].chat_mode.value == "general"

    job = claim(client)
    assert "คำตอบ 3" in job["messages"][1]["content"]
    answer(client, job, json.dumps({"chief_complaint": "ปวดเข่า"}))
    summary = rows(client, AiJob)[-1].result["summary"]
    assert summary["chief_complaint"] == "ปวดเข่า" and summary["onset"] == "ไม่ได้ระบุ"
    assert line.last == prompts.INTAKE_CLOSING  # สรุปไม่ถูกส่งให้คนไข้
    assert rows(client, IntakeRecord) == []  # ยังไม่ลงทะเบียน


def test_summary_is_filed_for_registered_patient_without_identity(client, line):
    say(client, "ปรึกษา")

    async def register():
        async with get_sessionmaker()() as db, db.begin():
            patient = Patient(first_name="สมหญิง", last_name="ใจดี", phone="0899999999")
            db.add(patient)
            await db.flush()
            await db.execute(update(LineAccount).values(patient_id=patient.id))

    client.portal.call(register)
    for i in range(4):
        say(client, f"คำตอบ {i}")
        job = claim(client)
        assert "สมหญิง" not in json.dumps(job, ensure_ascii=False)
        answer(client, job, json.dumps({"reply": "ต่อค่ะ", "done": True}))
    answer(client, claim(client), json.dumps({"chief_complaint": "ปวดเข่า"}))
    [record] = rows(client, IntakeRecord)
    assert record.source.value == "chat" and "ยังไม่ผ่านการตรวจ" in record.summary


# ---------------------------------------------------------------- ความปลอดภัย


def test_emergency_is_answered_without_ai(client, line):
    say(client, "ปวดหัว")
    running = claim(client)
    say(client, "แน่นหน้าอกมาก")
    assert "1669" in line.last
    assert answer(client, running, "ปวดมานานไหมคะ").status_code == 409  # คำตอบเก่าไม่ตามมาทับ
    assert len(line.replies) == 1


def test_emergency_works_when_worker_is_offline_or_human_mode(client, line, monkeypatch):
    say(client, "เจ้าหน้าที่")
    monkeypatch.setattr(ai_jobs, "_last_seen", None)
    say(client, "หายใจไม่ออก")
    assert "1669" in line.last


def test_medication_question_never_reaches_ai(client, line):
    say(client, "หยุดยาเบาหวานได้ไหมคะ")
    assert line.last == prompts.MEDICATION_TEXT
    assert claim(client) is None


def test_unsafe_ai_answer_is_replaced(client, line):
    say(client, "ปวดท้อง")
    answer(client, claim(client), "คุณน่าจะเป็นโรคกระเพาะ ทานยา 2 เม็ดค่ะ")
    assert line.last == prompts.BLOCKED_TEXT
    assert rows(client, AiJob)[0].result["blocked"] == "dose"


def test_human_mode_silences_ai_until_called_back(client, line):
    say(client, "ขอคุยกับเจ้าหน้าที่ค่ะ")
    assert line.last == prompts.HUMAN_TEXT
    say(client, "อยากนัดหมอ")
    assert claim(client) is None and len(line.replies) == 1
    say(client, "น้องฟ้า")
    assert line.last == prompts.BACK_TEXT


# ---------------------------------------------------------------- สวิตช์ / worker ไม่พร้อม


def test_off_and_test_mode(client, line, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "ai_chat_mode", "off")
    say(client, "สวัสดีค่ะ")
    monkeypatch.setattr(settings, "ai_chat_mode", "test")
    monkeypatch.setattr(settings, "ai_chat_test_accounts", "99")
    say(client, "แน่นหน้าอก")
    assert claim(client) is None and line.replies == []
    monkeypatch.setattr(settings, "ai_chat_test_accounts", "99, 1")
    say(client, "สวัสดีค่ะ")
    assert claim(client) is not None


def test_offline_worker_gives_one_fallback(client, line, monkeypatch):
    monkeypatch.setattr(ai_jobs, "_last_seen", None)
    say(client, "สวัสดีค่ะ")
    say(client, "มีใครอยู่ไหม")
    assert [m[1][0]["text"] for m in line.replies] == [prompts.FALLBACK_TEXT]


def test_worker_dying_midway_gives_fallback(client, line):
    say(client, "สวัสดีค่ะ")
    job = claim(client)
    client.portal.call(execute, update(AiJob).values(created_at=AiJob.created_at - timedelta(minutes=5)))
    client.portal.call(run_sweep, line)
    assert line.pushes[0][1][0]["text"] == prompts.FALLBACK_TEXT
    assert answer(client, job, "มาช้าค่ะ").status_code == 409


def test_errors_retry_then_fallback(client, line):
    say(client, "สวัสดีค่ะ")
    for _ in range(3):
        answer(client, claim(client), error="ollama: HTTP 500")
    assert claim(client) is None
    assert line.last == prompts.FALLBACK_TEXT


def test_worker_api_requires_token(client, monkeypatch):
    body = {"worker_id": "w1"}
    assert client.post("/ai-worker/claim", json=body).status_code == 401
    assert client.post("/ai-worker/claim", json=body, headers={"Authorization": "Bearer x"}).status_code == 401
    monkeypatch.setattr(get_settings(), "ai_worker_token", SecretStr("short"))
    assert client.post("/ai-worker/claim", json=body, headers={"Authorization": "Bearer short"}).status_code == 503


def test_other_worker_cannot_answer(client, line):
    say(client, "สวัสดีค่ะ")
    assert answer(client, claim(client), "แอบตอบ", worker="w2").status_code == 409
    assert line.replies == []
