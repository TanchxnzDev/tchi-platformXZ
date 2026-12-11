"""การเชื่อมต่อฐานข้อมูล PostgreSQL (SQLAlchemy 2 แบบ async)

- engine   = ตัวจัดการ connection pool ไป PostgreSQL (สร้างครั้งเดียวทั้งแอป)
- session  = "รอบการทำงาน" กับ DB 1 ครั้งต่อ 1 request
- get_session() ใช้กับ FastAPI Depends เพื่อให้ทุก request ได้ session ของตัวเอง แล้วปิดให้อัตโนมัติ
"""

from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings


@lru_cache
def get_engine() -> AsyncEngine:
    url = get_settings().database_url
    if not url:
        raise RuntimeError("ยังไม่ได้ตั้งค่า DATABASE_URL ในไฟล์ .env")
    # pool_pre_ping: เช็คว่า connection ยังใช้ได้ก่อนใช้ (กันปัญหา DB restart แล้ว connection ค้าง)
    return create_async_engine(url, pool_pre_ping=True)


@lru_cache
def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    # expire_on_commit=False: commit แล้วยังอ่านค่าใน object ได้ ไม่ต้อง query ใหม่
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def dispose_engine() -> None:
    """ปิด connection pool (ถ้าเคยสร้าง) แล้วล้าง cache"""
    if get_engine.cache_info().currsize:
        await get_engine().dispose()
    get_sessionmaker.cache_clear()
    get_engine.cache_clear()


async def get_session() -> AsyncIterator[AsyncSession]:
    async with get_sessionmaker()() as session:
        yield session
