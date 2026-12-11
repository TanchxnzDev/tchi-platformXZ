# แผนโครงการ tchiN — TCHI รุ่นใหม่ (FastAPI + PostgreSQL)

> สถานะ: **ร่างแผน v2 รอ user review** · วันที่ 2026-12-11
> อ้างอิงกฎ: `D:\tchi\developer_constitution.md` (19 Iron Rules)
> เปลี่ยนจาก v1: ใช้ **Bootstrap 5 อย่างเดียว** (ไม่มี library อื่น, ไม่มี CDN) และ **เว็บสาธารณะ = Landing Page หน้าเดียว** ส่วนคนไข้ใช้งานผ่าน LINE

---

## 1. เป้าหมาย

เขียนระบบ TCHI ใหม่บน VPS ด้วย FastAPI + PostgreSQL โดยคงความสามารถหลักไว้ และแก้ปัญหาของระบบ PHP เดิม

| ปัญหาเดิม | สิ่งที่ระบบใหม่ต้องทำได้ |
|---|---|
| ไฟล์ละ 1,000–1,700 บรรทัด ผสม UI/Logic/SQL | แยกชั้น route → service → repository |
| `database.sql` ไม่ตรงของจริง, migration รันใน webhook | Alembic migration เป็นไฟล์, **user รันเอง (R0)** |
| รหัส admin hardcode, ai_analyzer ไม่มี auth, log มีข้อมูลคนไข้ใน web root | Auth จริง + สิทธิ์ตาม role + log นอก web root |
| หน้าเว็บคนไข้เยอะ (register 1,745 บรรทัด, index, summary, profile) | **ย้ายประสบการณ์คนไข้เข้า LINE** — เว็บเหลือเท่าที่จำเป็น |
| ไม่มี Git | Git ตั้งแต่วันแรก (กฎ 4.6) |

### ขอบเขต — ทำ
1. **Landing Page** หน้าเดียว (สาธารณะ)
2. **LINE OA + AI "น้องฟ้า"** — ลงทะเบียน, ซักประวัติ, คุย, ส่งผลวิเคราะห์ ทั้งหมดใน LINE
3. **วิเคราะห์ 39 แกน / 10 โดเมน** + แนะนำโมดูลสมุนไพร
4. **หลังบ้านแอดมิน** (ภายใน ต้อง login)
5. **ข้อความตั้งเวลา** ติดตามอาการ
6. **ย้ายข้อมูล** จาก MySQL เดิม

### นอกขอบเขต (จดไว้ — กฎ 1.2)
- หน้าเว็บสำหรับคนไข้ดูผล (ใช้ Flex Message ใน LINE แทน — ถ้าวันหน้าต้องการค่อยเพิ่มเป็น LIFF)
- แอปมือถือ, ชำระเงิน, หลายภาษา

---

## 2. หน้าเว็บ: "Landing Page อย่างเดียวพอไหม?"

**สำหรับคนทั่วไปและคนไข้ — พอครับ** เพราะคนไข้ทำทุกอย่างใน LINE อยู่แล้ว
**แต่มี 2 อย่างที่ยังต้องเป็นหน้าเว็บ (ไม่ใช่สาธารณะ):**

| หน้า | ทำไมเลี่ยงไม่ได้ |
|---|---|
| **หลังบ้านแอดมิน** | ต้องดูรายชื่อคนไข้ ผลวิเคราะห์ อ่าน/ตอบแชทแทน AI ตั้งเวลาข้อความ — LINE OA Manager ทำส่วนนี้ไม่ได้ เพราะข้อมูลอยู่ใน DB ของเรา |
| **ฟอร์มลงทะเบียน (ตัดสินใจข้อ 10.1)** | ข้อมูลเยอะ (ชื่อ เลขบัตร วันเกิด น้ำหนัก ส่วนสูง โรคประจำตัว ...) — ดูทางเลือกด้านล่าง |

### การลงทะเบียน — 2 ทางเลือก (กฎ 3.2)
| | **ก. ฟอร์ม LIFF หน้าเดียว (เปิดใน LINE)** ⭐ แนะนำ | ข. ลงทะเบียนผ่านแชท (ถามทีละข้อ + ปุ่ม Quick Reply) |
|---|---|---|
| ความถูกต้องของข้อมูล | สูง — ตรวจรูปแบบได้ทันที (เลขบัตร 13 หลัก, วันที่) | ต่ำกว่า — คนพิมพ์ผิด/ตอบนอกเรื่อง ต้องให้ AI แกะ |
| ความง่ายสำหรับผู้สูงอายุ | ดี ถ้าฟอร์มแบ่งขั้นตอน ตัวใหญ่ | ดีมาก คุ้นกับการแชท |
| งานที่ต้องทำ | 1 หน้าเว็บ + LIFF SDK | ไม่มีหน้าเว็บ แต่ logic ในแชทซับซ้อน |
| หมายเหตุ | LIFF SDK ต้องโหลดจากโดเมน LINE (ข้อยกเว้นเดียวของ No CDN) | ไม่ต้องใช้ script ภายนอกเลย |

### สรุปหน้าเว็บทั้งหมด
| URL | ใครเห็น | หน้าที่ |
|---|---|---|
| `/` | สาธารณะ | **Landing Page** |
| `/register` | คนไข้ (เปิดจาก LINE) | ฟอร์มลงทะเบียน (ถ้าเลือก ก.) |
| `/admin/*` | เจ้าหน้าที่ (login) | หลังบ้าน |
| `/line/webhook` | LINE เท่านั้น | รับข้อความ (ไม่ใช่หน้าเว็บ) |

---

## 3. กติกา Frontend: Bootstrap 5 อย่างเดียว, No CDN

- ใช้ `bootstrap-5.3.8-dist/` ที่มีอยู่ → ย้ายไป `app/static/vendor/bootstrap/`
  ใช้เฉพาะ `bootstrap.min.css`, `bootstrap.bundle.min.js` (+ `.map`)
- **ไม่ใช้ library อื่น** — ทดแทนดังนี้
  | สิ่งที่ต้องการ | วิธีโดยไม่เพิ่ม library |
  |---|---|
  | ไอคอน | SVG inline ไม่กี่ตัวที่วาดเอง / ใส่ในไฟล์ `static/img/` |
  | ฟอนต์ไทย | ใช้ **ฟอนต์ระบบ** (`system-ui`, Leelawadee UI บน Windows, Thonburi บน iOS/Mac, Noto Sans Thai บน Android) — ไม่ต้องโหลดไฟล์ |
  | กราฟคะแนนแกน (หลังบ้าน) | `progress` bar ของ Bootstrap |
  | Animation | CSS transition + `IntersectionObserver` (JS ธรรมดาไม่กี่บรรทัด) |
- ปรับธีมผ่าน **CSS variables ของ Bootstrap 5.3** ในไฟล์ `static/css/theme.css` — **ไม่แก้ไฟล์ bootstrap.min.css**
- Content-Security-Policy: `default-src 'self'` (เพิ่มโดเมน LINE เฉพาะหน้า `/register` ถ้าใช้ LIFF)

---

## 4. Landing Page (อ้างอิงสไตล์ fastwork.com/selling)

> ใช้เป็น **แนวทางสไตล์** เท่านั้น ไม่ลอกโลโก้ ภาพ หรือข้อความของเขา

### สไตล์ที่ถอดมา
- พื้นขาวสะอาด ช่องว่างเยอะ
- Navbar ติดบน โปร่งแสง blur — โลโก้ซ้าย ปุ่ม "เพิ่มเพื่อน LINE" ขวา
- หัวข้อใหญ่กลางจอ 2 บรรทัด + การ์ดภาพลอยรอบๆ (collage) ขยับเล็กน้อย
- ปุ่มทรง pill: ปุ่มหลักสีเข้ม, ปุ่มรองขอบบาง
- การ์ดมุมโค้งใหญ่ ~20px เงานุ่ม, เลื่อนแล้วค่อยๆ โผล่
- Mobile First, ตัวอักษรเนื้อหา ≥ 17px, ปุ่มสูง ≥ 48px

### โครงหน้า (ร่าง — เนื้อหาจริงรอ user)
| ส่วน | เนื้อหา |
|---|---|
| 1. Hero | หัวข้อ + คำโปรย + ปุ่ม "เพิ่มเพื่อน LINE ปรึกษาน้องฟ้า" + การ์ดลอย (ภาพสมุนไพร/ผลวิเคราะห์ตัวอย่าง) |
| 2. ทำงานอย่างไร | 3 ขั้น: เพิ่มเพื่อน LINE → คุยกับน้องฟ้า/ลงทะเบียน → รับผลวิเคราะห์และคำแนะนำ |
| 3. TSPI 39 แกน | อธิบายแนวคิด 10 โดเมนแบบการ์ด (ภาษาง่าย) |
| 4. สมุนไพร/โมดูลเด่น | การ์ดตัวอย่าง 4–6 ตัว (ดึงจาก DB หรือกำหนดเอง) |
| 5. ตัวอย่างผลวิเคราะห์ | ภาพหน้าจอ Flex Message ใน LINE (ข้อมูลสมมุติ) |
| 6. เกี่ยวกับคลินิก / ติดต่อ | ที่อยู่ เวลาทำการ เบอร์โทร QR Code LINE (ไฟล์ภาพ local) |
| 7. Footer | นโยบายความเป็นส่วนตัว (PDPA) |

> ข้อสังเกต: ต้องระวังถ้อยคำเรื่องสรรพคุณสมุนไพรให้ถูกต้องตามข้อกำหนดโฆษณาผลิตภัณฑ์สุขภาพ — ให้ user/คลินิกตรวจเนื้อหาก่อนขึ้นจริง

### Design tokens (ร่าง)
```css
--tchi-primary:     #1F6F5C;  /* เขียวสมุนไพร (รอยืนยันสีแบรนด์) */
--tchi-dark:        #18181B;
--tchi-muted:       #71717A;
--tchi-bg:          #FAFAFA;
--tchi-radius-lg:   20px;
--tchi-radius-pill: 999px;
--tchi-shadow:      0 4px 24px rgba(0,0,0,.06);
```

---

## 5. ประสบการณ์คนไข้ใน LINE

| ขั้น | เกิดอะไรขึ้น |
|---|---|
| เพิ่มเพื่อน | ข้อความต้อนรับ + ปุ่มลงทะเบียน |
| ลงทะเบียน | ฟอร์ม LIFF (ก.) หรือแชท (ข.) → บันทึก DB → ผูก LINE UID |
| ซักประวัติ (Intake) | น้องฟ้าถามอาการ/การกิน/การขับถ่าย ตามโหมด intake เดิม |
| วิเคราะห์ | ระบบวิเคราะห์ 39 แกน → แอดมินตรวจ (ถ้าต้องการ) → ส่ง **Flex Message** สรุปผล: แกนหลัก 3 / รอง 3 / สนับสนุน 3 + สมุนไพรแนะนำ |
| คุยทั่วไป | น้องฟ้าตอบโดยอ้างอิงคลังความรู้ + ข้อมูลคนไข้; แอดมินกดรับช่วงตอบเองได้ |
| ติดตามอาการ | ข้อความตั้งเวลาตาม phase |
| Rich Menu | ปุ่มลัด: ลงทะเบียน / ผลของฉัน (ส่ง Flex ล่าสุด) / ปรึกษา / ติดต่อคลินิก |

---

## 6. Tech Stack

| ส่วน | เลือก |
|---|---|
| ภาษา | Python 3.12+ |
| Web | FastAPI + Jinja2 (render Landing / Register / Admin) |
| Database | PostgreSQL 16+ |
| ORM / Migration | SQLAlchemy 2 (async) + asyncpg + Alembic |
| Config | pydantic-settings อ่าน `.env` |
| LINE | `line-bot-sdk` (ทางการ) |
| AI | ชั้น `ai/` กลาง รองรับ Gemini / Groq / DeepSeek สลับได้ |
| Password | argon2 |
| Test | pytest + httpx |
| Package | `uv` |
| Server | Nginx → Uvicorn (systemd) |

### จุดที่ต้องเลือก (ค่าแนะนำ ⭐)
- **งานเบื้องหลัง:** ⭐ BackgroundTasks + worker เช็คตาราง ทุกนาที / Redis + arq
- **ค้นคลังความรู้:** ⭐ PostgreSQL full-text / pgvector
- **Deploy:** ⭐ ติดตั้งตรง (Nginx + systemd) / Docker Compose

---

## 7. โครงสร้างโฟลเดอร์

```
tchiN/
├── PLAN.md  README.md  .env.example  .gitignore  pyproject.toml
├── docs/modules/            ← 1 module = 1 md (กฎ 6.1)
├── alembic/                 ← migration (R0)
├── app/
│   ├── main.py
│   ├── core/                ← config, security, logging, db
│   ├── models/  schemas/  repositories/  services/
│   ├── ai/                  ← provider กลาง + prompt
│   ├── line/                ← webhook, Flex templates, rich menu
│   ├── routers/             ← landing, register, admin, line
│   ├── templates/           ← base.html, landing.html, register.html, admin/
│   └── static/
│       ├── vendor/bootstrap/   ← ไฟล์ Bootstrap 5.3.8 เท่านั้น
│       ├── css/theme.css
│       ├── js/app.js
│       └── img/                ← โลโก้, QR, ภาพ landing, ไอคอน SVG
├── scripts/                 ← import คลังความรู้, ย้ายข้อมูล (user รันเอง)
├── knowledge/               ← axes/*.md, products/*.md, *.json ต้นฉบับ
└── tests/
```

---

## 8. ฐานข้อมูล PostgreSQL (ร่าง)

| ตาราง | หน้าที่ |
|---|---|
| `patients` | ข้อมูลคนไข้ (`citizen_id` เข้ารหัส + hash สำหรับค้นหา) |
| `patient_line_accounts` | ผูก LINE UID |
| `intake_records` | ข้อมูลซักประวัติ (JSONB) |
| `assessments` | ผลวิเคราะห์แต่ละครั้ง (model, version prompt, สถานะตรวจโดยแอดมิน) |
| `assessment_axis_scores` | คะแนนรายแกน 1 แถว/แกน |
| `assessment_recommendations` | สมุนไพรที่แนะนำ |
| `domains`, `axes`, `sub_axes` | คลังความรู้ 10 โดเมน / 39 แกน |
| `products`, `axis_product_links` | โมดูลสมุนไพร (ล้างรายการซ้ำ) + ความสัมพันธ์กับแกน |
| `chat_messages` | แชท patient / admin / ai + media |
| `scheduled_messages` | ข้อความตั้งเวลา (pending/sent/failed + retry) |
| `staff_users` | แอดมิน (argon2, role) |
| `audit_logs` | ใครดู/แก้ข้อมูลคนไข้คนไหน |
| `ai_call_logs` | สถิติการเรียก AI (ไม่เก็บข้อความเต็ม) |

รายละเอียดคอลัมน์ → `docs/modules/database.md` + migration ใน Phase 1 (review ก่อนรัน)

---

## 9. ความปลอดภัย

| เรื่อง | วิธี |
|---|---|
| Secret | `.env` บน VPS (สิทธิ์ 600), ไม่ commit, ไม่มีค่า fallback ในโค้ด |
| ⚠️ Secret เดิม | รหัส DB เคย hardcode ใน `config_db.php` → **rotate ทุกตัว** (DB, API keys, LINE token) |
| คนไข้ | ยืนยันตัวตนด้วย LINE: webhook ตรวจ `X-Line-Signature` บังคับ; ฟอร์ม LIFF ตรวจ ID token กับ LINE ฝั่ง server |
| แอดมิน | argon2 + จำกัดครั้งที่ผิด + (เสนอ) 2FA, cookie HttpOnly/Secure, CSRF ทุกฟอร์ม |
| สิทธิ์ | ทุก endpoint ข้อมูลคนไข้ต้องเป็น staff ที่ login แล้ว + บันทึก audit log |
| PDPA | เข้ารหัสเลขบัตร, log ปิดบังข้อมูล, ไฟล์รูปจากแชทอยู่นอก web root |
| HTTP | HTTPS (Let's Encrypt), CSP `'self'`, HSTS, rate limit ที่ Nginx |
| Debug | ไม่มีหน้า debug บน production; `/docs` เปิดเฉพาะ dev |

---

## 10. แผนงานเป็นเฟส

แต่ละเฟสจบด้วย **user test เอง + module md + commit**
ป้าย: **R0** = user รันเอง · **R1** = AI เขียน user review ทุกบรรทัด · **R2** = AI เขียน user ตรวจ

| เฟส | งาน | ผลลัพธ์ที่ user ตรวจได้ | ระดับ |
|---|---|---|---|
| **0. ตั้งต้น** | git init, โครงโฟลเดอร์, `.env.example`, FastAPI + `base.html` ใช้ Bootstrap local | เปิด `localhost:8000` → DevTools แท็บ Network ไม่มีไฟล์จากโดเมนอื่น | R2 / R0 |
| **1. Landing Page** | `theme.css` + หน้า `/` ครบ 7 ส่วน (เนื้อหาสมมุติก่อน) | เปิดบนมือถือ/คอม ดูความสวยและความเร็ว | R2 |
| **2. ฐานข้อมูล** | models + Alembic migration แรก | user รัน `alembic upgrade head` เห็นตาราง | R1 / R0 |
| **3. คลังความรู้** | import 39 แกน + สมุนไพร, รายงานรายการซ้ำให้ user ตัดสิน | ตารางรายการซ้ำ → user เลือก → import | R1 / R0 |
| **4. หลังบ้าน: Login** | staff_users, login, session, CSRF, audit log | login ได้/ผิดรหัสถูกล็อก/เข้าหน้าโดยไม่ login ไม่ได้ | R1 |
| **5. LINE พื้นฐาน** | webhook + signature, follow event, rich menu, เก็บแชท | เพิ่มเพื่อน LINE ทดสอบ แล้วเห็นข้อความใน DB | R1 |
| **6. ลงทะเบียน** | ฟอร์ม LIFF (ก.) หรือ flow แชท (ข.) | ลงทะเบียนจริงผ่าน LINE ทดสอบ | R1 |
| **7. น้องฟ้า (AI)** | ชั้น AI กลาง, intake/general mode, รับรูป, RAG | คุยทดสอบหลายสถานการณ์ | R1 |
| **8. วิเคราะห์ 39 แกน** | service วิเคราะห์ + Flex Message ผลลัพธ์ | วิเคราะห์คนไข้ทดสอบ เทียบกับระบบเดิม | R1 |
| **9. หลังบ้าน: งานหลัก** | รายชื่อคนไข้, หน้าคนไข้, ผลวิเคราะห์ (progress bar), กล่องแชทรับช่วงจาก AI | ใช้งานตาม flow แอดมินจริง | R1/R2 |
| **10. ข้อความตั้งเวลา** | worker + หน้าจัดการ | ตั้งข้อความอีก 2 นาที แล้วได้รับจริง | R1 |
| **11. ย้ายข้อมูล** | script MySQL → PostgreSQL (dry-run ก่อน) | จำนวนแถวก่อน/หลังตรงกัน | R0 |
| **12. ขึ้น VPS** | Nginx, systemd, HTTPS, backup รายวัน, สลับ webhook | user deploy เองตาม runbook | R0 |

> Landing Page อยู่เฟส 1 เพราะไม่พึ่งส่วนอื่น ทำเสร็จแล้วขึ้น VPS ใช้งานก่อนได้เลย

### การสลับระบบ (ไม่ให้ LINE หลุด)
1. ทดสอบกับ **LINE channel ทดสอบ** จนผ่าน
2. ย้ายข้อมูลรอบซ้อม → ตรวจ
3. วันจริง: ย้ายข้อมูล → เปลี่ยน Webhook URL → เฝ้าดู log
4. เก็บระบบเดิม read-only ≥ 1 เดือน เผื่อถอยกลับ

---

## 11. สิ่งที่ต้องให้ user ตัดสินใจ / เตรียม

1. **การลงทะเบียน:** ก. ฟอร์ม LIFF ⭐ / ข. ผ่านแชท
2. ยืนยันค่าแนะนำ: งานเบื้องหลัง / ค้นคลังความรู้ / Deploy
3. **เนื้อหา Landing:** ชื่อคลินิกที่จะแสดง, คำโปรย, ที่อยู่, เวลาทำการ, ภาพ, โลโก้, QR LINE, สีแบรนด์
4. LINE channel ทดสอบแยกจากของจริง
5. ข้อมูลเดิมที่จะย้าย (ทั้งหมด / เฉพาะคนไข้ + แชท + ผลวิเคราะห์)
6. Rotate secret เดิม
7. ผู้ให้บริการ AI หลัก

---

## 12. เริ่ม Phase 0 (user รันเอง — กฎ 5.3)

```powershell
cd D:\tchiN
git init
```
