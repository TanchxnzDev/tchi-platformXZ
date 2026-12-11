# Module: Phase 4 — ระบบเข้าสู่ระบบหลังบ้าน

## ทำอะไร
- หน้า `/admin/login` (เข้าสู่ระบบ), `POST /admin/logout` (ออกจากระบบ), `/admin` (Dashboard สรุปตัวเลข)
- รหัสผ่านเก็บแบบ **argon2id** (ไม่มีรหัสจริงใน DB) แทนรหัส `password123` ที่ hardcode ในระบบเดิม
- **session ฝั่ง server** (ตาราง `staff_sessions`) — cookie เก็บแค่ token สุ่ม, DB เก็บ sha256 ของ token
- **ล็อกบัญชี** 15 นาที เมื่อใส่รหัสผิดติดกัน 5 ครั้ง
- **CSRF** ทุกฟอร์ม (double-submit cookie)
- **audit log** ทุกเหตุการณ์: `login_success`, `login_failed` (พร้อมเหตุผล), `account_locked`, `login_blocked_locked`, `logout`
- script `scripts/create_staff.py` สร้างบัญชี / รีเซ็ตรหัส (รีเซ็ตแล้วออกจากระบบทุกเครื่อง)

## ทำไมถึงทำแบบนี้
| เรื่อง | เลือก | ทางเลือกอื่น / เหตุผล |
|---|---|---|
| session | เก็บใน DB | cookie เซ็นลายเซ็น (Starlette SessionMiddleware) ง่ายกว่า แต่ **ยกเลิก session ทันทีไม่ได้** (ออกจากระบบ/ปิดบัญชี/รีเซ็ตรหัส) — ข้อมูลคนไข้จึงเลือกแบบ DB |
| อายุ session | ไม่ใช้งาน 30 นาที / สูงสุด 12 ชม. | ตั้งใน `.env` ได้ (`SESSION_IDLE_MINUTES`, `SESSION_MAX_HOURS`) |
| CSRF | double-submit cookie (`SameSite=Strict`, `HttpOnly`) | token ผูก session — ใช้กับหน้า login (ยังไม่มี session) ไม่ได้ |
| ข้อความ error | เหมือนกันทั้ง "ไม่มีผู้ใช้" และ "รหัสผิด" | กันการเดาว่า username ไหนมีจริง; กรณี "ไม่มีผู้ใช้" ยังคำนวณ argon2 ให้ใช้เวลาเท่ากัน |
| redirect หลัง login | ยอมเฉพาะ path ที่ขึ้นต้น `/admin` | กัน open redirect (`?next=https://เว็บปลอม`) |
| cookie | `HttpOnly`, `Secure`, `Path=/admin` | JavaScript อ่านไม่ได้, ส่งเฉพาะ https, ไม่ส่งไปหน้าอื่น |
| หน้าแอดมิน | `Cache-Control: no-store`, `noindex` | ไม่ให้เบราว์เซอร์/proxy เก็บข้อมูลคนไข้, ไม่ให้ search engine เก็บ |

## โครงสร้างไฟล์
| ไฟล์ | หน้าที่ |
|---|---|
| `app/core/security.py` | hash/verify รหัสผ่าน, ตรวจความแข็งรหัส, token, เทียบค่าแบบเวลาคงที่ |
| `app/services/auth.py` | ตรวจรหัส + ล็อกบัญชี + audit, สร้าง/ตรวจ/ยกเลิก session |
| `app/routers/admin_deps.py` | `current_staff`, `require_roles(...)`, CSRF, cookie, กัน open redirect |
| `app/routers/admin.py` | route login / logout / dashboard |
| `app/templates/admin/` | `base.html`, `login.html`, `dashboard.html`, `error.html` |
| `app/models/staff.py` | เพิ่ม `StaffSession` |
| `alembic/versions/..._staff_sessions.py` | migration ตาราง `staff_sessions` |
| `scripts/create_staff.py` | สร้างบัญชี / รีเซ็ตรหัส |
| `tests/conftest.py`, `tests/test_admin_auth.py` | test กับฐาน `tchi_test` (แยกจาก dev) |

## สร้างแอดมินคนแรก
```powershell
python -m uv run python scripts/create_staff.py --username <ชื่อ> --name "ชื่อที่แสดง" --role admin
```
พิมพ์รหัสผ่านในหน้าต่าง (ไม่แสดงบนจอ) — ต้องยาว ≥ 12 ตัว มีตัวพิมพ์ใหญ่ เล็ก และตัวเลข

## ผลทดสอบ (2026-12-11)
- `pytest`: 32 passed (ใหม่ 9 tests): ต้อง login ก่อน, cookie ปลอดภัย, token เก็บแบบ hash, ข้อความ error เหมือนกัน, CSRF ปลอมถูกปฏิเสธ, ล็อกหลังผิด 5 ครั้ง, บัญชีปิดใช้งาน login ไม่ได้, logout แล้ว cookie เก่าใช้ไม่ได้, idle เกินเวลาต้อง login ใหม่, `next` ชี้ออกนอกเว็บไม่ได้
- เบราว์เซอร์: `/admin` พาไปหน้า login ถูกต้อง, ใส่รหัสผิดขึ้นข้อความ error และล้างช่องรหัส
- **test พบ bug จริง 1 จุด:** `request.client.host` ไม่ได้เป็น IP เสมอ (เช่น unix socket) → คอลัมน์ `INET` ปฏิเสธ → แก้ให้เก็บเฉพาะ IP ที่ถูกต้อง

## จุดที่ต้องระวัง
- บน production ต้องรัน uvicorn ด้วย `--proxy-headers --forwarded-allow-ips=127.0.0.1` หลัง Nginx ไม่งั้น IP ใน audit log จะเป็น IP ของ Nginx
- ล็อกบัญชีกันเดารหัสต่อ "บัญชี" ได้ แต่ควรเพิ่ม rate limit ต่อ IP ที่ Nginx ด้วย (Phase 12)
- `require_roles(...)` พร้อมใช้ แต่ยังไม่มีหน้าที่จำกัด role — จะใช้กับหน้าจัดการบัญชีเจ้าหน้าที่
- บัญชี `devadmin` มีเฉพาะฐาน dev รหัสอยู่ใน `.env` (`DEV_ADMIN_PASSWORD`) — ห้ามสร้างบน production
- dev server บน Windows: ตัว reload อัตโนมัติค้างได้ ถ้าเห็นหน้าเก่า/404 ให้ restart server
