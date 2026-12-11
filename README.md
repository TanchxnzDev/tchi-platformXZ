# TCHI (tchiN)

ระบบดูแลสุขภาพองค์รวม: Landing Page → เพิ่มเพื่อน LINE → ใช้งานต่อใน LINE
Stack: FastAPI · PostgreSQL · Jinja2 · Bootstrap 5 (ไฟล์ local, ไม่ใช้ CDN)

- แผนงาน: [PLAN.md](PLAN.md)
- บันทึกแต่ละโมดูล: [docs/modules/](docs/modules/)

## รันบนเครื่อง (dev)

ต้องมี Python 3.12+ (เครื่อง dev ใช้ 3.15 ตาม `.python-version`) และ [uv](https://docs.astral.sh/uv/)
ติดตั้ง uv ด้วย `python -m pip install uv` — บนเครื่องนี้เรียกผ่าน `python -m uv` (ไม่ได้อยู่ใน PATH)

```powershell
python -m uv sync
Copy-Item .env.example .env
python -m uv run uvicorn app.main:app --reload
```
เปิด http://localhost:8000

## ทดสอบ

```powershell
python -m uv run pytest
```
