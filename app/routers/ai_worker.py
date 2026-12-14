"""API ให้ worker บนเครื่อง AI ในคลินิก (worker เป็นฝ่ายต่อเข้ามา คลินิกไม่ต้องเปิดพอร์ต)

POST /ai-worker/claim             หยิบงาน (204 = ไม่มีงาน) — การถามนี้คือการรายงานตัวว่าออนไลน์
POST /ai-worker/jobs/{id}/result  ส่งคำตอบ
"""

import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_session, get_sessionmaker
from app.core.security import tokens_match
from app.line.client import LineClient
from app.routers.line_webhook import optional_line_client
from app.services import ai_jobs

log = logging.getLogger(__name__)

MIN_TOKEN_LENGTH = 32
SWEEP_SECONDS = 20


def require_worker(request: Request) -> None:
    secret = get_settings().ai_worker_token
    if not secret or len(secret) < MIN_TOKEN_LENGTH:
        raise HTTPException(status_code=503, detail="AI worker not configured")
    given = request.headers.get("authorization", "").removeprefix("Bearer ")
    if not tokens_match(given, secret.get_secret_value()):
        raise HTTPException(status_code=401, detail="Unauthorized")


router = APIRouter(prefix="/ai-worker", include_in_schema=False, dependencies=[Depends(require_worker)])


class ClaimBody(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    worker_id: str = Field(min_length=1, max_length=64)


class ResultBody(ClaimBody):
    content: str | None = Field(None, max_length=20_000)
    error: str | None = Field(None, max_length=300)
    model: str | None = Field(None, max_length=100)
    latency_ms: int | None = Field(None, ge=0)
    input_tokens: int | None = Field(None, ge=0)
    output_tokens: int | None = Field(None, ge=0)


@router.post("/claim")
async def claim(body: ClaimBody, db: AsyncSession = Depends(get_session)):
    ai_jobs.worker_seen()
    job = await ai_jobs.claim(db, body.worker_id)
    await db.commit()
    return job if job else Response(status_code=204)


@router.post("/jobs/{job_id}/result")
async def result(
    job_id: int,
    body: ResultBody,
    db: AsyncSession = Depends(get_session),
    line: LineClient | None = Depends(optional_line_client),
):
    ai_jobs.worker_seen()
    try:
        await ai_jobs.apply_result(db, job_id, body.worker_id, body.model_dump(exclude={"worker_id"}), line)
    except ai_jobs.StaleJob:
        raise HTTPException(status_code=409, detail="Job is no longer yours") from None
    await db.commit()
    return {"status": "ok"}


async def sweep_forever() -> None:
    """เก็บกวาดงานค้างเป็นระยะ — ทำงานแม้เครื่อง AI ปิดอยู่ คนไข้จึงไม่รอเก้อ"""
    while True:
        await asyncio.sleep(SWEEP_SECONDS)
        try:
            async with get_sessionmaker()() as db:
                await ai_jobs.sweep(db, optional_line_client())
                await db.commit()
        except Exception as exc:
            log.error("เก็บกวาดงาน AI ไม่สำเร็จ: %s", type(exc).__name__)
