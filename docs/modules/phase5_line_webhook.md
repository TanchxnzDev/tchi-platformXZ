# Module: Phase 5 — LINE Webhook พื้นฐาน

## ทำอะไร
- `POST /line/webhook` รับ event จาก LINE: **ตรวจลายเซ็นทุกครั้ง** → ตอบ 200 ทันที → จัดการ event เบื้องหลัง
- **follow** (เพิ่มเพื่อน): สร้าง/อัปเดต `line_accounts`, ดึงชื่อ+รูปโปรไฟล์, ส่งข้อความต้อนรับ, บันทึกข้อความต้อนรับในประวัติแชท
- **unfollow** (บล็อก): ตั้ง `is_following = false`
- **message**: บันทึกลง `chat_messages` (ข้อความ, สติกเกอร์, รูป ฯลฯ — ชนิดอื่นเก็บ metadata ใน `payload`)
- กลุ่ม/ห้องแชท และ event ที่ยังไม่รองรับ → ข้าม (log ไว้)
- script `scripts/setup_rich_menu.py` สร้างเมนู 4 ปุ่ม (ลงทะเบียน / ผลของฉัน / ปรึกษาน้องฟ้า / ติดต่อคลินิก)

## ทำไมถึงทำแบบนี้
| เรื่อง | เลือก | เหตุผล |
|---|---|---|
| เชื่อม LINE | เขียน client เอง (`app/line/client.py`) ด้วย httpx2 | ใช้แค่ไม่กี่ endpoint; SDK ทางการดึง aiohttp และอื่น ๆ ซึ่งอาจยังไม่มีสำหรับ Python 3.15; อ่านได้ครบในไฟล์เดียว |
| ลายเซ็น | HMAC-SHA256 + `compare_digest` | **บังคับเสมอ** (ระบบเดิมข้ามการตรวจได้ถ้าไม่ได้ตั้ง secret) — ไม่ตั้ง secret = ตอบ 503 |
| ตอบ LINE | บันทึก DB → 200 → ส่งข้อความตอบใน BackgroundTasks | บันทึกไม่ได้ตอบ 503 ให้ LINE ส่งซ้ำ (แก้ใน Phase 6); งานช้า (AI ใน Phase 7) ไม่ทำให้ webhook timeout |
| ข้อความซ้ำ | `line_message_id` unique + `ON CONFLICT DO NOTHING` | LINE ส่ง event ซ้ำได้ (redelivery) |
| สร้างบัญชี | `INSERT ... ON CONFLICT DO NOTHING` แล้วค่อย select | กัน 2 event มาพร้อมกันแล้วสร้างบัญชีซ้ำ |
| ความผิดพลาด | commit แยกทีละ event; ส่งข้อความไม่สำเร็จก็ยังบันทึก DB | event หนึ่งพังไม่ลากอันอื่น |
| log | ไม่ log เนื้อหาข้อความ / body | ระบบเดิมเขียน payload ทั้งก้อนลง `webhook_log.txt` (มีข้อความคนไข้) |

## โครงสร้างไฟล์
| ไฟล์ | หน้าที่ |
|---|---|
| `app/line/client.py` | ตรวจลายเซ็น, reply / push / get_profile |
| `app/line/events.py` | รูปแบบข้อมูล webhook (Pydantic) |
| `app/line/handlers.py` | จัดการ follow / unfollow / message |
| `app/line/messages.py` | ข้อความที่น้องฟ้าส่ง (แก้ที่นี่ที่เดียว) |
| `app/routers/line_webhook.py` | route `/line/webhook` |
| `scripts/setup_rich_menu.py` | สร้าง Rich Menu |
| `tests/test_line_webhook.py` | 9 tests ด้วย payload สมมุติ + LINE client ปลอม |

## ผลทดสอบ (2026-12-11)
`pytest`: 41 passed (ใหม่ 9): ลายเซ็นปลอม/ไม่มี → 400 และไม่บันทึกอะไร, Verify จาก Console → 200, follow สร้างบัญชี+ดึงโปรไฟล์+ส่งต้อนรับ, ข้อความซ้ำบันทึกครั้งเดียว, สติกเกอร์เก็บ metadata, unfollow, ข้าม event กลุ่ม, ส่งข้อความไม่สำเร็จข้อมูลไม่หาย

**ยังไม่ได้ทดสอบกับ LINE จริง** — ต้องมี (1) LINE channel ทดสอบ และ (2) URL https สาธารณะให้ LINE ส่ง webhook มา

## ขั้นตอนต่อกับ LINE จริง
1. สร้าง channel ทดสอบใน LINE Developers Console (Messaging API) → ใส่ `LINE_CHANNEL_SECRET`, `LINE_CHANNEL_ACCESS_TOKEN` ใน `.env`
2. ตั้ง Webhook URL เป็น `https://<โดเมน>/line/webhook` → กด Verify → เปิด "Use webhook"
3. ปิด "Auto-reply messages" และ "Greeting messages" ของ OA (ไม่งั้นตอบซ้อนกับน้องฟ้า)
4. ออกแบบรูปเมนู 2500×1686 แล้วรัน `scripts/setup_rich_menu.py --image <ไฟล์>`

## จุดที่ต้องระวัง
- ปุ่ม Rich Menu ส่ง postback (`action=register` ฯลฯ) — `register` ตอบปุ่มเปิดฟอร์มแล้ว (Phase 6) ปุ่มอื่นตอบว่ากำลังเตรียม
- รูป/วิดีโอที่ส่งมา: ตอนนี้เก็บแค่ metadata ยังไม่ดาวน์โหลดไฟล์ (Phase 7 พร้อมการอ่านรูปด้วย AI)
- BackgroundTasks: ถ้าแอป restart ระหว่างทำงาน อาจไม่ได้ส่งข้อความตอบ แต่ข้อความของคนไข้ถูกบันทึกแล้ว
