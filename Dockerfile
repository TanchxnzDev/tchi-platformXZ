# TCHI web app — image สำหรับ VPS
# build: docker compose build web   (ดู deploy/staging/)

FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON=/usr/local/bin/python3.13 \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/opt/venv/bin:$PATH"

RUN pip install --no-cache-dir "uv==0.13.14"

WORKDIR /app

# ติดตั้ง dependency ก่อน (layer นี้ถูก cache ถ้า pyproject/uv.lock ไม่เปลี่ยน → build ครั้งต่อไปเร็ว)
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY scripts ./scripts

# ไม่รันด้วย root
RUN useradd --system --uid 10001 --no-create-home tchi
USER tchi

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"

# --proxy-headers: เชื่อ X-Forwarded-For/Proto จาก Nginx (พอร์ตนี้ไม่เปิดออกนอก docker network)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
