"""จุดเริ่มต้นของแอป: สร้าง FastAPI, ผูก router, เสิร์ฟไฟล์ static

รันด้วย:  python -m uv run uvicorn app.main:app --reload
"""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import get_settings
from app.core.db import dispose_engine
from app.core.security_headers import add_security_headers
from app.core.templating import templates
from app.line.client import close_line_client
from app.routers import admin, admin_chats, ai_worker, landing, line_webhook, register
from app.routers.admin_deps import LoginRequired, login_redirect_url

settings = get_settings()
STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    sweeper = asyncio.create_task(ai_worker.sweep_forever()) if settings.ai_chat_mode != "off" else None
    yield
    if sweeper:
        sweeper.cancel()
    await close_line_client()
    await dispose_engine()  # ปิด connection pool ตอนปิดแอป


app = FastAPI(
    title=settings.app_name,
    # หน้า /docs เปิดเฉพาะเครื่อง dev — บน production ปิด เพื่อไม่เปิดเผยโครงสร้าง API
    docs_url="/docs" if settings.is_dev else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.is_dev else None,
    lifespan=lifespan,
)

app.middleware("http")(add_security_headers)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.include_router(landing.router)
app.include_router(admin.router)
app.include_router(admin_chats.router)
app.include_router(line_webhook.router)
app.include_router(register.router)
app.include_router(ai_worker.router)


@app.exception_handler(LoginRequired)
async def login_required_handler(request: Request, exc: LoginRequired):
    return RedirectResponse(login_redirect_url(exc.next_path), status_code=303)


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: HTTPException):
    """หน้า error ของแอดมินเป็น HTML ภาษาไทย (ส่วนอื่นตอบ JSON ตามปกติ)"""
    if request.url.path.startswith("/admin"):
        return templates.TemplateResponse(
            request,
            "admin/error.html",
            {"page_title": "เกิดข้อผิดพลาด", "status_code": exc.status_code, "message": exc.detail, "staff": None},
            status_code=exc.status_code,
        )
    from fastapi.exception_handlers import http_exception_handler

    return await http_exception_handler(request, exc)


@app.get("/healthz", include_in_schema=False)
async def healthz():
    """ให้ Nginx / ระบบเฝ้าดูเช็คว่าแอปยังทำงานอยู่"""
    return {"status": "ok"}
