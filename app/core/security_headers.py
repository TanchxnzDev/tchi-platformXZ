"""ใส่ HTTP security headers ให้ทุก response (กฎ 4.4 ZERO TRUST)

Content-Security-Policy (CSP) บอกเบราว์เซอร์ว่า "โหลดไฟล์ได้จากโดเมนเราเท่านั้น"
→ บังคับกติกา No CDN ไปในตัว: ถ้าเผลอใส่ลิงก์ CDN เบราว์เซอร์จะบล็อกและแจ้งใน Console
→ กันสคริปต์แปลกปลอม (XSS) ด้วย เพราะ inline <script> จะถูกบล็อก

img-src มี data: เพราะ Bootstrap ใช้ภาพ SVG แบบ data: ใน CSS (เช่น ลูกศร dropdown, ปุ่มเมนูมือถือ)
"""

from fastapi import Request

CSP = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self'",
        "img-src 'self' data:",
        "font-src 'self'",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)

SECURITY_HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    if request.url.path.startswith("/admin"):
        # หน้าแอดมินมีข้อมูลคนไข้ → ห้ามเบราว์เซอร์/proxy เก็บ cache
        response.headers["Cache-Control"] = "no-store"
    return response
