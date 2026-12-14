"""ทดสอบ models และ migration (Phase 2) — ไม่ต้องมี PostgreSQL"""

import io

from alembic import command
from alembic.config import Config
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.models import Base

EXPECTED_TABLES = {
    "ai_jobs",
    "staff_users",
    "staff_sessions",
    "patients",
    "line_accounts",
    "intake_records",
    "domains",
    "axes",
    "sub_axes",
    "products",
    "axis_product_links",
    "assessments",
    "assessment_axis_scores",
    "assessment_recommendations",
    "chat_messages",
    "scheduled_messages",
    "audit_logs",
    "ai_call_logs",
}


def test_all_tables_defined():
    assert set(Base.metadata.tables) == EXPECTED_TABLES


def test_every_table_compiles_for_postgresql():
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=postgresql.dialect()))
        assert f"CONSTRAINT pk_{table.name} PRIMARY KEY" in ddl


def test_no_plain_citizen_id_column():
    """เลขบัตรประชาชนต้องไม่มีคอลัมน์แบบข้อความธรรมดา (ต้องเข้ารหัส + HMAC)"""
    cols = set(Base.metadata.tables["patients"].columns.keys())
    assert "citizen_id" not in cols
    assert {"citizen_id_encrypted", "citizen_id_hmac"} <= cols


def test_migration_renders_offline_sql(monkeypatch):
    """migration ต้องแปลงเป็น SQL ได้ครบทุกตาราง (โหมด --sql ไม่ต่อ DB จริง)"""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    buffer = io.StringIO()
    cfg = Config("alembic.ini", stdout=buffer)
    cfg.output_buffer = buffer
    command.upgrade(cfg, "head", sql=True)
    sql = buffer.getvalue()
    for name in EXPECTED_TABLES:
        assert f"CREATE TABLE {name} " in sql
