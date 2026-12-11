"""จุดเริ่มต้นของแอป: สร้าง FastAPI, ผูก router, เสิร์ฟไฟล์ static

รันด้วย:  uv run uvicorn app.main:app --reload
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.core.config import get_settings
from app.core.security_headers import add_security_headers
from app.routers import landing

settings = get_settings()
STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title=settings.app_name,
    # หน้า /docs เปิดเฉพาะเครื่อง dev — บน production ปิด เพื่อไม่เปิดเผยโครงสร้าง API
    docs_url="/docs" if settings.is_dev else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.is_dev else None,
)

app.middleware("http")(add_security_headers)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.include_router(landing.router)


@app.get("/healthz", include_in_schema=False)
async def healthz():
    """ให้ Nginx / ระบบเฝ้าดูเช็คว่าแอปยังทำงานอยู่"""
    return {"status": "ok"}
