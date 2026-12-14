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

# หน้า /register ต้องโหลด LIFF SDK จาก LINE — ข้อยกเว้นเดียวของกติกา No CDN (PLAN.md หัวข้อ 3)
REGISTER_CSP = CSP.replace(
    "script-src 'self'", "script-src 'self' https://static.line-scdn.net"
).replace(
    "connect-src 'self'", "connect-src 'self' https://api.line.me https://liffsdk.line-scdn.net"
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
    path = request.url.path
    is_register = path == "/register" or path.startswith("/register/")
    if is_register:
        response.headers["Content-Security-Policy"] = REGISTER_CSP
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    if is_register or path.startswith("/admin"):
        # มีข้อมูลคนไข้ → ห้ามเบราว์เซอร์/proxy เก็บ cache
        response.headers["Cache-Control"] = "no-store"
    return response
