# Module: Phase 6 — ลงทะเบียนผ่าน LINE (LIFF)

## ทำอะไร
- หน้า `/register` เปิดใน LINE เป็นฟอร์ม 3 ขั้น: ข้อมูลส่วนตัว → ติดต่อและร่างกาย → สุขภาพเบื้องต้น + ความยินยอม
- บันทึกลง `patients` + `intake_records` (source=form) แล้วผูกกับ `line_accounts` + ลง `audit_logs`
- ข้อความต้อนรับและ Rich Menu มีปุ่มเปิดฟอร์ม ปุ่มเมนูที่ยังไม่พร้อมจะตอบว่ากำลังเตรียม (เดิมเงียบ)
- แก้ webhook: บันทึกลง DB **ก่อน** ตอบ LINE ถ้าบันทึกไม่ได้ตอบ 503 ให้ LINE ส่งซ้ำ

ไม่มี migration ใหม่ — ตารางจาก Phase 2 รองรับอยู่แล้ว

## ทำไมถึงทำแบบนี้
| เรื่อง | เลือก | เหตุผล |
|---|---|---|
| ยืนยันตัวตน | ส่ง ID token ให้ LINE ตรวจที่ server | user ID ที่หน้าเว็บส่งมาปลอมได้ |
| เลขบัตร | Fernet (ถอดได้) + HMAC (ค้นหา/กันซ้ำ) | DB หลุดก็อ่านเลขไม่ได้ |
| เลขบัตรซ้ำกับบัญชี LINE อื่น | ไม่ผูกให้ แจ้งให้ติดต่อคลินิก + audit | แค่รู้เลขบัตรคนอื่นต้องไม่เข้าถึงประวัติเขาได้ |
| กดส่งซ้ำ | ล็อกแถว `line_accounts` (FOR UPDATE) + unique ใน DB | ได้คนไข้แค่ 1 คน |
| วันเกิด | เลือก วัน/เดือน/ปี พ.ศ. | ช่อง date ของมือถือสลับ ค.ศ./พ.ศ. ทำให้สับสน |
| จำนวนช่อง | ตัดรายได้ การศึกษา Facebook สถานภาพ ฯลฯ จากฟอร์มเดิม | PDPA ให้เก็บเท่าที่จำเป็น; การนอน/ขับถ่าย/อาหาร น้องฟ้าจะถามใน Phase 7 |
| CSP | เปิดโดเมน LINE เฉพาะ `/register` | หน้าอื่นยังเป็น `'self'` ล้วน |

## โครงสร้างไฟล์
| ไฟล์ | หน้าที่ |
|---|---|
| `app/routers/register.py` | หน้าเว็บ, `/register/status`, `/register/submit` |
| `app/schemas/registration.py` | ตรวจข้อมูลทุกช่อง + ข้อความ error ไทย |
| `app/services/registration.py` | บันทึกใน transaction เดียว |
| `app/core/pii.py` | เข้ารหัส / HMAC / ตรวจเลขบัตร |
| `app/line/liff.py` | ตรวจ ID token กับ LINE |
| `app/content/registration.py` | ตัวเลือกในฟอร์ม + ข้อความยินยอม |
| `app/templates/register.html`, `app/static/js/register.js` | หน้าฟอร์ม |
| `tests/test_registration.py` | ทดสอบทั้งหมดด้วยข้อมูลสมมุติ |

## ตั้งค่า
1. LINE Developers Console → สร้าง **LINE Login channel** ใน **Provider เดียวกับ** Messaging API channel
   (คนละ Provider = user ID คนละค่า ฟอร์มจะผูกกับแชทไม่ได้)
2. แท็บ LIFF → Add: Endpoint URL `https://<โดเมน>/register`, Size `Full`, Scope `openid` + `profile`
3. ใส่ `LINE_LOGIN_CHANNEL_ID` และ `LIFF_ID` ใน `.env` แล้ว Publish ตัว Login channel
4. สร้างกุญแจ (แต่ละเครื่องใช้คนละชุด):
   ```powershell
   python -m uv run python -c "from cryptography.fernet import Fernet; import secrets; print('CITIZEN_ID_ENCRYPTION_KEY=' + Fernet.generate_key().decode()); print('CITIZEN_ID_HMAC_KEY=' + secrets.token_urlsafe(48))"
   ```
5. Messaging API → เปิด **Webhook redelivery** ด้วย ไม่งั้น LINE จะไม่ส่งซ้ำเมื่อเราตอบ 503

ตั้งค่าไม่ครบ → `/register` ตอบ 503 "ยังไม่เปิดให้ลงทะเบียน" ส่วนอื่นทำงานปกติ

## จุดที่ต้องระวัง
- **สำรองกุญแจเลขบัตรไว้นอกเครื่อง** — หายแล้วถอดเลขเดิมไม่ได้ และเปลี่ยน HMAC key แล้วจะตรวจเลขซ้ำไม่ได้
- ข้อความยินยอมยังเป็น**ร่าง** (`2026-12-draft`) ต้องให้คลินิกตรวจก่อนใช้จริง
- รับเฉพาะเลขบัตรประชาชนไทย ยังไม่รองรับ passport
- ควรเพิ่ม rate limit ที่ Nginx สำหรับ `/register/` (Phase 12)
- ยังไม่ได้ทดสอบกับ LINE จริง (ต้องมี HTTPS + LIFF ID)
