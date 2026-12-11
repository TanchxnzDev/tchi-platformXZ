"""ทดสอบเบื้องต้น Phase 0: แอปเปิดได้, ไม่มี CDN, มี security headers"""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_healthz():
    res = client.get("/healthz")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_landing_uses_local_bootstrap_only():
    res = client.get("/")
    assert res.status_code == 200
    html = res.text
    assert "/static/vendor/bootstrap/css/bootstrap.min.css" in html
    # กติกา No CDN: ห้ามมีลิงก์ไปโดเมนอื่นใน <link> / <script>
    assert "cdn" not in html.lower()
    assert 'src="http' not in html
    assert 'href="http' not in html


def test_security_headers():
    res = client.get("/")
    assert "default-src 'self'" in res.headers["content-security-policy"]
    assert res.headers["x-content-type-options"] == "nosniff"


def test_bootstrap_files_served():
    assert client.get("/static/vendor/bootstrap/css/bootstrap.min.css").status_code == 200
    assert client.get("/static/vendor/bootstrap/js/bootstrap.bundle.min.js").status_code == 200
