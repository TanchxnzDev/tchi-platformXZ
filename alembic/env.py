"""Alembic: ตัวรัน migration

- อ่าน DATABASE_URL จาก .env (ผ่าน app.core.config) — ไม่เขียนรหัสผ่านใน alembic.ini
- target_metadata = ตารางทั้งหมดจาก app.models → ใช้กับ `alembic revision --autogenerate`

คำสั่งที่ใช้บ่อย (R0: รันบน production โดย user เท่านั้น):
    python -m uv run alembic upgrade head          # อัปเดต DB ให้เป็นเวอร์ชันล่าสุด
    python -m uv run alembic upgrade head --sql    # ดู SQL ที่จะรัน โดยไม่แตะ DB
    python -m uv run alembic downgrade -1          # ถอยกลับ 1 เวอร์ชัน
"""

import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context
from app.core.config import get_settings
from app.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_url(offline: bool = False) -> str:
    url = get_settings().database_url
    if url:
        return url
    if offline:
        # โหมด --sql แค่พิมพ์ SQL ไม่ได้ต่อ DB จริง จึงใช้ URL หลอกได้
        return "postgresql+asyncpg://offline/offline"
    raise RuntimeError("ยังไม่ได้ตั้งค่า DATABASE_URL ในไฟล์ .env")


def run_migrations_offline() -> None:
    context.configure(
        url=get_url(offline=True),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    engine = create_async_engine(get_url(), poolclass=pool.NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_async_migrations())
