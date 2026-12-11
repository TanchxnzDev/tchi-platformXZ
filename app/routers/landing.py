"""หน้าเว็บสาธารณะ: Landing Page"""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.content import landing as content
from app.core.config import get_settings
from app.core.templating import templates

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
async def landing_page(request: Request):
    settings = get_settings()
    return templates.TemplateResponse(
        request,
        "landing.html",
        {
            "page_title": "TCHI — ดูแลสุขภาพองค์รวมผ่าน LINE",
            "line_url": settings.line_add_friend_url,
            "clinic": content.CLINIC,
            "stats": content.STATS,
            "steps": content.STEPS,
            "domains": content.DOMAINS,
            "approach": content.APPROACH,
            "sample": content.SAMPLE_RESULT,
        },
    )
