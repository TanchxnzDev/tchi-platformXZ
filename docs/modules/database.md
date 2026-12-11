# Module: Phase 2 — ฐานข้อมูล PostgreSQL

## ทำอะไร
- ออกแบบ 16 ตารางด้วย SQLAlchemy 2 (`app/models/`) และ migration แรกด้วย Alembic
- `app/core/db.py` สร้าง connection pool และ session ต่อ request (ใช้กับ FastAPI `Depends`)
- migration อ่าน `DATABASE_URL` จาก `.env` — ไม่มีรหัสผ่านใน `alembic.ini`

## ตาราง
| กลุ่ม | ตาราง | หมายเหตุ |
|---|---|---|
| เจ้าหน้าที่ | `staff_users` | รหัสผ่าน argon2, role admin/clinician/viewer, ล็อกเมื่อใส่ผิดหลายครั้ง |
| คนไข้ | `patients` | เลขบัตร = `citizen_id_encrypted` (ถอดได้ด้วย key) + `citizen_id_hmac` (ค้นหา/กันซ้ำ), ข้อมูลฟอร์มอื่นๆ ใน `extra` (JSONB) |
| | `line_accounts` | 1 แถว / 1 LINE user — มีได้ก่อนลงทะเบียน (`patient_id` ว่าง), `chat_mode` = general/intake/human |
| | `intake_records` | ซักประวัติ 1 รอบ เก็บ JSONB, ที่มา form/chat/staff |
| คลังความรู้ | `domains` (10), `axes` (39), `sub_axes` | id กำหนดเองให้ตรงเลขเอกสาร |
| | `products`, `axis_product_links` | สมุนไพร + ความสัมพันธ์กับแกน (many-to-many) |
| ผลวิเคราะห์ | `assessments` | สถานะ draft → reviewed → sent, เก็บ provider/model/prompt_version |
| | `assessment_axis_scores` | **1 แถว/แกน** คะแนน 0–10 (CHECK), tier primary/secondary/supporting |
| | `assessment_recommendations` | สมุนไพรที่แนะนำในการประเมินนั้น |
| ข้อความ | `chat_messages` | ทุกข้อความ patient/ai/staff/system, `line_message_id` unique กัน webhook ซ้ำ |
| | `scheduled_messages` | pending/sent/failed/cancelled + จำนวนครั้งที่ลอง |
| บันทึก | `audit_logs` | ใครทำอะไรกับข้อมูลใคร (PDPA) |
| | `ai_call_logs` | ความเร็ว/token/error ของการเรียก AI — ไม่เก็บข้อความคนไข้ |

## ทำไมถึงทำแบบนี้
- **แยกคะแนนรายแกนเป็นแถว** แทนก้อน JSON แบบเดิม → query ได้ เช่น "คนไข้ที่ Gut Barrier ≥ 8" และทำกราฟแนวโน้มได้
- **แยก `line_accounts` ออกจาก `patients`** → คนที่ยังไม่ลงทะเบียนก็คุยและมีประวัติแชทได้ (เดิมต้องทำ `citizen_id` ให้เป็น NULL ได้ใน webhook)
- **enum เก็บเป็น VARCHAR + CHECK** ไม่ใช้ ENUM type ของ PostgreSQL → เพิ่มค่าใหม่ได้ง่ายใน migration
- **HMAC ไม่ใช่ hash ธรรมดา** สำหรับเลขบัตร: เลข 13 หลักมีรูปแบบจำกัด hash ธรรมดาไล่เดาย้อนได้ HMAC ต้องมี secret key
- **TIMESTAMPTZ ทุกคอลัมน์เวลา** → ไม่สับสนเรื่อง timezone ระหว่างเครื่อง dev กับ VPS
- **naming convention** ของ constraint/index → migration ในอนาคตอ้างชื่อได้แน่นอน
- ทางเลือกที่ไม่ได้ใช้: เก็บผลวิเคราะห์เป็น JSONB ก้อนเดียว (ง่ายกว่าตอนเขียน แต่ทำสถิติยาก)

## โครงสร้างไฟล์
| ไฟล์ | หน้าที่ |
|---|---|
| `app/models/base.py` | Base, naming convention, TimestampMixin, `str_enum()` |
| `app/models/staff.py` · `patient.py` · `knowledge.py` · `assessment.py` · `messaging.py` · `logs.py` | ตารางแยกตามกลุ่ม |
| `app/models/__init__.py` | รวมทุก model ให้ Alembic เห็น |
| `app/core/db.py` | engine / session |
| `alembic.ini`, `alembic/env.py` | ตั้งค่า Alembic |
| `alembic/versions/2026_12_11_1147-97bd767eafcf_initial_schema.py` | migration แรก (16 ตาราง) |
| `tests/test_models.py` | เช็คครบ 16 ตาราง, compile เป็น SQL ของ PostgreSQL ได้, ไม่มีคอลัมน์เลขบัตรแบบข้อความ, migration แปลงเป็น SQL ได้ |

## คำสั่ง (R0 — บน production ให้ user รันเอง)
```powershell
python -m uv run alembic upgrade head --sql   # ดู SQL ก่อน ไม่แตะ DB
python -m uv run alembic upgrade head         # สร้าง/อัปเดตตาราง
python -m uv run alembic check                # เช็คว่า models กับ DB ตรงกัน
python -m uv run alembic downgrade -1         # ถอยกลับ 1 เวอร์ชัน
```

## จุดที่ต้องระวัง
- **migration แรกยังไม่ได้รันบน PostgreSQL จริง** — เครื่อง dev ยังไม่มี PostgreSQL; ตรวจได้แค่ระดับ SQL (โหมด `--sql`)
- migration แรกสร้างโดยให้ Alembic เทียบ models กับฐานข้อมูลว่าง แล้วนำโค้ดที่ได้มาใส่ไฟล์ — migration ถัดไปให้ใช้ `alembic revision --autogenerate` กับ DB จริงตามปกติ แล้ว **อ่านทุกบรรทัดก่อนรัน**
- `alembic.ini` ต้องเป็นตัวอักษรอังกฤษล้วน — Windows อ่านไฟล์นี้ด้วย encoding cp1252 ใส่ภาษาไทยแล้ว error
- การเข้ารหัส/HMAC เลขบัตรจริงจะเขียนใน Phase ลงทะเบียน (ต้องเพิ่ม key ใน `.env`)
