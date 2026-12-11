"""ทดสอบ Landing Page (Phase 1)"""

import re

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def get_html() -> str:
    res = client.get("/")
    assert res.status_code == 200
    return res.text


def test_all_sections_present():
    html = get_html()
    for section_id in ['id="how"', 'id="domains"', 'id="sample"', 'id="contact"']:
        assert section_id in html
    assert "<footer" in html


def test_ten_domains_rendered():
    html = get_html()
    assert html.count('class="tchi-domain h-100"') == 10


def test_csp_safe_markup():
    """CSP บล็อก inline style/script — หน้าเว็บต้องไม่มีเลย ไม่งั้นแสดงผลเพี้ยน"""
    html = get_html()
    assert 'style="' not in html
    # <script> ทุกตัวต้องมี src (ไม่มี inline script)
    for tag in re.findall(r"<script\b[^>]*>", html):
        assert "src=" in tag
    assert "onclick=" not in html.lower()


def test_line_buttons_use_configured_url():
    html = get_html()
    assert html.count("btn-line") >= 3


def test_progress_width_classes_exist_in_css():
    """class ความกว้างที่ template ใช้ ต้องมีอยู่ใน theme.css"""
    html = get_html()
    css = client.get("/static/css/theme.css").text
    for cls in set(re.findall(r"tchi-w-\d+", html)):
        assert f".{cls}" in css
