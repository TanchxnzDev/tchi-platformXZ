"""หน้าเว็บสาธารณะ: Landing Page (Phase 0 = หน้าทดสอบ, Phase 1 = หน้าจริง)"""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.core.templating import templates

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
async def landing_page(request: Request):
    return templates.TemplateResponse(request, "landing.html", {"page_title": "TCHI"})
