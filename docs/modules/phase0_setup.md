# Module: Phase 0 — ตั้งต้นโปรเจค

## ทำอะไร
- วางโครงโปรเจค FastAPI ตามโครงสร้างใน `PLAN.md`
- เสิร์ฟ Bootstrap 5.3.8 จากไฟล์ของเราเอง (`app/static/vendor/bootstrap/`) — ไม่ใช้ CDN
- หน้า `/` เป็นหน้าทดสอบธีม (ปุ่ม pill, การ์ดโค้ง, navbar โปร่งแสง, scroll reveal)
- `/healthz` สำหรับเช็คว่าแอปทำงาน
- ใส่ security headers (CSP `'self'`) ทุก response

## ทำไมถึงทำแบบนี้
- **pydantic-settings** อ่าน `.env` และตรวจชนิดข้อมูล — ไม่มี secret ในโค้ด
- **CSP `default-src 'self'`** บังคับกติกา No CDN ด้วยเบราว์เซอร์เอง: ถ้าใครเผลอใส่ลิงก์ภายนอก จะถูกบล็อกและเห็น error ใน Console ทันที
- **แยก `routers/` และ `core/`** ตั้งแต่แรก เพื่อไม่ให้กลับไปเป็นไฟล์ยาวพันบรรทัดแบบเดิม
- **ฟอนต์ระบบ** แทนการโหลดฟอนต์ เพื่อใช้ Bootstrap อย่างเดียวตามที่ตกลง
- ทางเลือกที่ไม่ได้ใช้: ใส่ Bootstrap ผ่าน npm/build tool — ไม่จำเป็นเพราะใช้ไฟล์ dist ตรงๆ ได้

## โครงสร้างไฟล์
| ไฟล์ | หน้าที่ |
|---|---|
| `app/main.py` | สร้างแอป, ผูก middleware/static/router, ปิด `/docs` บน prod |
| `app/core/config.py` | อ่านค่าจาก `.env` |
| `app/core/security_headers.py` | CSP และ header ความปลอดภัย |
| `app/core/templating.py` | Jinja2 ใช้ร่วมกัน |
| `app/routers/landing.py` | หน้า `/` |
| `app/templates/base.html` | โครง HTML กลาง โหลด Bootstrap local |
| `app/templates/landing.html` | หน้าทดสอบ (Phase 1 จะเป็นหน้าจริง) |
| `app/static/css/theme.css` | design tokens + override Bootstrap |
| `app/static/js/app.js` | scroll reveal |
| `tests/test_smoke.py` | ทดสอบหน้าเปิดได้, ไม่มี CDN, มี header |

## จุดที่ต้องระวัง
- CSP บล็อก `<script>` และ `style=""` แบบ inline — ต้องเขียน JS/CSS เป็นไฟล์ใน `static/` เสมอ
- หน้า `/register` (LIFF) ใน Phase 6 ต้องเพิ่มโดเมน LINE ใน CSP **เฉพาะหน้านั้น**
- สีแบรนด์ใน `theme.css` ยังเป็นค่าร่าง
- ลิงก์ static ใน template ใช้ `url_for(...).path` (path แบบ relative) — ถ้าใช้ `url_for` เฉยๆ จะได้ URL เต็ม `http://host/...` ซึ่งเสี่ยงได้ `http` ปนบนเว็บ `https` ตอนอยู่หลัง Nginx
- เครื่อง dev ใช้ Python 3.15 ของระบบ: ลองให้ uv ดาวน์โหลด Python 3.13 แล้วติดตั้งไม่สำเร็จ (โฟลเดอร์ใน AppData ของแอป) — บน VPS ใช้ 3.12/3.13 ได้ โค้ดไม่ได้ใช้ฟีเจอร์เฉพาะ 3.15
- dev dependency ใช้ `httpx2` เพราะ Starlette รุ่นปัจจุบันเตือนว่า `httpx` เลิกรองรับใน TestClient

## ผลทดสอบ (2026-12-11)
- `pytest`: 4 passed
- เปิดหน้า `/` ในเบราว์เซอร์: โหลดไฟล์ 4 ไฟล์ จาก `localhost` ทั้งหมด, Console ไม่มี error, แสดงผลถูกทั้งจอคอมและมือถือ 375px

## อ้างอิง
- Bootstrap 5.3 CSS variables: https://getbootstrap.com/docs/5.3/customize/css-variables/
- FastAPI Templates: https://fastapi.tiangolo.com/advanced/templates/
