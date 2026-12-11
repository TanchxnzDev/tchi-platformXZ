"""initial schema — ตารางทั้งหมดของ Phase 2 (16 ตาราง)

Revision ID: 97bd767eafcf
Revises: 
Create Date: 2026-12-11 11:47:06.121719

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import Text
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '97bd767eafcf'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('audit_logs',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('actor_type', sa.Enum('staff', 'patient', 'system', name='actor_type', native_enum=False, create_constraint=True, length=20), nullable=False),
    sa.Column('actor_id', sa.BigInteger(), nullable=True),
    sa.Column('action', sa.String(length=50), nullable=False),
    sa.Column('target_type', sa.String(length=50), nullable=True),
    sa.Column('target_id', sa.BigInteger(), nullable=True),
    sa.Column('ip_address', postgresql.INET(), nullable=True),
    sa.Column('user_agent', sa.String(length=500), nullable=True),
    sa.Column('detail', postgresql.JSONB(astext_type=Text()), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_audit_logs'))
    )
    op.create_index(op.f('ix_audit_logs_created_at'), 'audit_logs', ['created_at'], unique=False)
    op.create_index('ix_audit_logs_target', 'audit_logs', ['target_type', 'target_id'], unique=False)
    op.create_table('domains',
    sa.Column('id', sa.SmallInteger(), autoincrement=False, nullable=False),
    sa.Column('code', sa.String(length=20), nullable=False),
    sa.Column('name_en', sa.String(length=255), nullable=False),
    sa.Column('name_th', sa.String(length=255), nullable=True),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_domains')),
    sa.UniqueConstraint('code', name=op.f('uq_domains_code'))
    )
    op.create_table('patients',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('citizen_id_encrypted', sa.LargeBinary(), nullable=True),
    sa.Column('citizen_id_hmac', sa.String(length=64), nullable=True),
    sa.Column('prefix', sa.String(length=30), nullable=True),
    sa.Column('first_name', sa.String(length=100), nullable=False),
    sa.Column('last_name', sa.String(length=100), nullable=False),
    sa.Column('sex', sa.Enum('male', 'female', 'other', name='sex', native_enum=False, create_constraint=True, length=20), nullable=True),
    sa.Column('birth_date', sa.Date(), nullable=True),
    sa.Column('phone', sa.String(length=20), nullable=True),
    sa.Column('email', sa.String(length=255), nullable=True),
    sa.Column('weight_kg', sa.Numeric(precision=5, scale=1), nullable=True),
    sa.Column('height_cm', sa.Numeric(precision=5, scale=1), nullable=True),
    sa.Column('extra', postgresql.JSONB(astext_type=Text()), server_default='{}', nullable=False),
    sa.Column('consent_accepted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('consent_version', sa.String(length=20), nullable=True),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_patients')),
    sa.UniqueConstraint('citizen_id_hmac', name=op.f('uq_patients_citizen_id_hmac'))
    )
    op.create_table('products',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('code', sa.String(length=50), nullable=False),
    sa.Column('name', sa.String(length=255), nullable=False),
    sa.Column('category', sa.String(length=255), nullable=True),
    sa.Column('ingredients', sa.Text(), nullable=True),
    sa.Column('mechanism', sa.Text(), nullable=True),
    sa.Column('bioactive_markers', sa.Text(), nullable=True),
    sa.Column('extra', postgresql.JSONB(astext_type=Text()), server_default='{}', nullable=False),
    sa.Column('source_file', sa.String(length=255), nullable=True),
    sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_products')),
    sa.UniqueConstraint('code', name=op.f('uq_products_code'))
    )
    op.create_index(op.f('ix_products_name'), 'products', ['name'], unique=False)
    op.create_table('staff_users',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('username', sa.String(length=50), nullable=False),
    sa.Column('display_name', sa.String(length=100), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('role', sa.Enum('admin', 'clinician', 'viewer', name='staff_role', native_enum=False, create_constraint=True, length=20), nullable=False),
    sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('failed_login_count', sa.SmallInteger(), server_default='0', nullable=False),
    sa.Column('locked_until', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_staff_users')),
    sa.UniqueConstraint('username', name=op.f('uq_staff_users_username'))
    )
    op.create_table('ai_call_logs',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('provider', sa.String(length=30), nullable=False),
    sa.Column('model', sa.String(length=100), nullable=True),
    sa.Column('purpose', sa.String(length=50), nullable=False),
    sa.Column('patient_id', sa.BigInteger(), nullable=True),
    sa.Column('status_code', sa.Integer(), nullable=True),
    sa.Column('latency_ms', sa.Integer(), nullable=True),
    sa.Column('input_tokens', sa.Integer(), nullable=True),
    sa.Column('output_tokens', sa.Integer(), nullable=True),
    sa.Column('error', sa.String(length=1000), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['patient_id'], ['patients.id'], name=op.f('fk_ai_call_logs_patient_id_patients'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ai_call_logs'))
    )
    op.create_index(op.f('ix_ai_call_logs_created_at'), 'ai_call_logs', ['created_at'], unique=False)
    op.create_index(op.f('ix_ai_call_logs_patient_id'), 'ai_call_logs', ['patient_id'], unique=False)
    op.create_table('axes',
    sa.Column('id', sa.SmallInteger(), autoincrement=False, nullable=False),
    sa.Column('code', sa.String(length=20), nullable=False),
    sa.Column('domain_id', sa.SmallInteger(), nullable=False),
    sa.Column('name_en', sa.String(length=255), nullable=False),
    sa.Column('name_th', sa.String(length=255), nullable=True),
    sa.Column('description', sa.Text(), nullable=True),
    sa.ForeignKeyConstraint(['domain_id'], ['domains.id'], name=op.f('fk_axes_domain_id_domains')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_axes')),
    sa.UniqueConstraint('code', name=op.f('uq_axes_code'))
    )
    op.create_index(op.f('ix_axes_domain_id'), 'axes', ['domain_id'], unique=False)
    op.create_table('intake_records',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('patient_id', sa.BigInteger(), nullable=False),
    sa.Column('source', sa.Enum('form', 'chat', 'staff', name='intake_source', native_enum=False, create_constraint=True, length=20), nullable=False),
    sa.Column('data', postgresql.JSONB(astext_type=Text()), server_default='{}', nullable=False),
    sa.Column('summary', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['patient_id'], ['patients.id'], name=op.f('fk_intake_records_patient_id_patients'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_intake_records'))
    )
    op.create_index(op.f('ix_intake_records_patient_id'), 'intake_records', ['patient_id'], unique=False)
    op.create_table('line_accounts',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('line_user_id', sa.String(length=64), nullable=False),
    sa.Column('patient_id', sa.BigInteger(), nullable=True),
    sa.Column('display_name', sa.String(length=255), nullable=True),
    sa.Column('picture_url', sa.String(length=1024), nullable=True),
    sa.Column('is_following', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('chat_mode', sa.Enum('general', 'intake', 'human', name='chat_mode', native_enum=False, create_constraint=True, length=20), server_default='general', nullable=False),
    sa.Column('last_message_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['patient_id'], ['patients.id'], name=op.f('fk_line_accounts_patient_id_patients'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_line_accounts')),
    sa.UniqueConstraint('line_user_id', name=op.f('uq_line_accounts_line_user_id'))
    )
    op.create_index(op.f('ix_line_accounts_patient_id'), 'line_accounts', ['patient_id'], unique=False)
    op.create_table('assessments',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('patient_id', sa.BigInteger(), nullable=False),
    sa.Column('intake_record_id', sa.BigInteger(), nullable=True),
    sa.Column('status', sa.Enum('draft', 'reviewed', 'sent', 'failed', name='assessment_status', native_enum=False, create_constraint=True, length=20), server_default='draft', nullable=False),
    sa.Column('ai_provider', sa.String(length=30), nullable=True),
    sa.Column('ai_model', sa.String(length=100), nullable=True),
    sa.Column('prompt_version', sa.String(length=30), nullable=True),
    sa.Column('ai_raw_response', postgresql.JSONB(astext_type=Text()), nullable=True),
    sa.Column('summary', sa.Text(), nullable=True),
    sa.Column('reviewed_by_id', sa.BigInteger(), nullable=True),
    sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['intake_record_id'], ['intake_records.id'], name=op.f('fk_assessments_intake_record_id_intake_records'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['patient_id'], ['patients.id'], name=op.f('fk_assessments_patient_id_patients'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['reviewed_by_id'], ['staff_users.id'], name=op.f('fk_assessments_reviewed_by_id_staff_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_assessments'))
    )
    op.create_index(op.f('ix_assessments_patient_id'), 'assessments', ['patient_id'], unique=False)
    op.create_table('axis_product_links',
    sa.Column('axis_id', sa.SmallInteger(), nullable=False),
    sa.Column('product_id', sa.BigInteger(), nullable=False),
    sa.Column('note', sa.Text(), nullable=True),
    sa.ForeignKeyConstraint(['axis_id'], ['axes.id'], name=op.f('fk_axis_product_links_axis_id_axes'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_axis_product_links_product_id_products'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('axis_id', 'product_id', name=op.f('pk_axis_product_links'))
    )
    op.create_table('chat_messages',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('line_account_id', sa.BigInteger(), nullable=False),
    sa.Column('sender', sa.Enum('patient', 'ai', 'staff', 'system', name='sender', native_enum=False, create_constraint=True, length=20), nullable=False),
    sa.Column('staff_id', sa.BigInteger(), nullable=True),
    sa.Column('message_type', sa.Enum('text', 'image', 'sticker', 'flex', 'other', name='message_type', native_enum=False, create_constraint=True, length=20), server_default='text', nullable=False),
    sa.Column('text', sa.Text(), nullable=True),
    sa.Column('media_path', sa.String(length=500), nullable=True),
    sa.Column('payload', postgresql.JSONB(astext_type=Text()), nullable=True),
    sa.Column('line_message_id', sa.String(length=64), nullable=True),
    sa.Column('is_read_by_staff', sa.Boolean(), server_default='false', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['line_account_id'], ['line_accounts.id'], name=op.f('fk_chat_messages_line_account_id_line_accounts'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['staff_id'], ['staff_users.id'], name=op.f('fk_chat_messages_staff_id_staff_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_chat_messages')),
    sa.UniqueConstraint('line_message_id', name=op.f('uq_chat_messages_line_message_id'))
    )
    op.create_index('ix_chat_messages_account_created', 'chat_messages', ['line_account_id', 'created_at'], unique=False)
    op.create_table('scheduled_messages',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('line_account_id', sa.BigInteger(), nullable=False),
    sa.Column('phase_name', sa.String(length=50), nullable=True),
    sa.Column('send_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('message_text', sa.Text(), nullable=True),
    sa.Column('message_payload', postgresql.JSONB(astext_type=Text()), nullable=True),
    sa.Column('status', sa.Enum('pending', 'sent', 'failed', 'cancelled', name='schedule_status', native_enum=False, create_constraint=True, length=20), server_default='pending', nullable=False),
    sa.Column('attempts', sa.SmallInteger(), server_default='0', nullable=False),
    sa.Column('last_error', sa.Text(), nullable=True),
    sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_by_id', sa.BigInteger(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['created_by_id'], ['staff_users.id'], name=op.f('fk_scheduled_messages_created_by_id_staff_users'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['line_account_id'], ['line_accounts.id'], name=op.f('fk_scheduled_messages_line_account_id_line_accounts'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_scheduled_messages'))
    )
    op.create_index('ix_scheduled_messages_status_send_at', 'scheduled_messages', ['status', 'send_at'], unique=False)
    op.create_table('sub_axes',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('axis_id', sa.SmallInteger(), nullable=False),
    sa.Column('code', sa.String(length=5), nullable=False),
    sa.Column('name', sa.String(length=255), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.ForeignKeyConstraint(['axis_id'], ['axes.id'], name=op.f('fk_sub_axes_axis_id_axes'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_sub_axes')),
    sa.UniqueConstraint('axis_id', 'code', name='uq_sub_axes_axis_code')
    )
    op.create_table('assessment_axis_scores',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('assessment_id', sa.BigInteger(), nullable=False),
    sa.Column('axis_id', sa.SmallInteger(), nullable=False),
    sa.Column('score', sa.SmallInteger(), nullable=False),
    sa.Column('tier', sa.Enum('primary', 'secondary', 'supporting', name='axis_tier', native_enum=False, create_constraint=True, length=20), nullable=True),
    sa.Column('rationale', sa.Text(), nullable=True),
    sa.CheckConstraint('score BETWEEN 0 AND 10', name=op.f('ck_assessment_axis_scores_score_range')),
    sa.ForeignKeyConstraint(['assessment_id'], ['assessments.id'], name=op.f('fk_assessment_axis_scores_assessment_id_assessments'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['axis_id'], ['axes.id'], name=op.f('fk_assessment_axis_scores_axis_id_axes')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_assessment_axis_scores')),
    sa.UniqueConstraint('assessment_id', 'axis_id', name='uq_assessment_axis_scores_assessment_axis')
    )
    op.create_index(op.f('ix_assessment_axis_scores_axis_id'), 'assessment_axis_scores', ['axis_id'], unique=False)
    op.create_table('assessment_recommendations',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('assessment_id', sa.BigInteger(), nullable=False),
    sa.Column('product_id', sa.BigInteger(), nullable=True),
    sa.Column('axis_id', sa.SmallInteger(), nullable=True),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('sort_order', sa.SmallInteger(), server_default='0', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['assessment_id'], ['assessments.id'], name=op.f('fk_assessment_recommendations_assessment_id_assessments'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['axis_id'], ['axes.id'], name=op.f('fk_assessment_recommendations_axis_id_axes')),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_assessment_recommendations_product_id_products'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_assessment_recommendations'))
    )
    op.create_index(op.f('ix_assessment_recommendations_assessment_id'), 'assessment_recommendations', ['assessment_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_assessment_recommendations_assessment_id'), table_name='assessment_recommendations')
    op.drop_table('assessment_recommendations')
    op.drop_index(op.f('ix_assessment_axis_scores_axis_id'), table_name='assessment_axis_scores')
    op.drop_table('assessment_axis_scores')
    op.drop_table('sub_axes')
    op.drop_index('ix_scheduled_messages_status_send_at', table_name='scheduled_messages')
    op.drop_table('scheduled_messages')
    op.drop_index('ix_chat_messages_account_created', table_name='chat_messages')
    op.drop_table('chat_messages')
    op.drop_table('axis_product_links')
    op.drop_index(op.f('ix_assessments_patient_id'), table_name='assessments')
    op.drop_table('assessments')
    op.drop_index(op.f('ix_line_accounts_patient_id'), table_name='line_accounts')
    op.drop_table('line_accounts')
    op.drop_index(op.f('ix_intake_records_patient_id'), table_name='intake_records')
    op.drop_table('intake_records')
    op.drop_index(op.f('ix_axes_domain_id'), table_name='axes')
    op.drop_table('axes')
    op.drop_index(op.f('ix_ai_call_logs_patient_id'), table_name='ai_call_logs')
    op.drop_index(op.f('ix_ai_call_logs_created_at'), table_name='ai_call_logs')
    op.drop_table('ai_call_logs')
    op.drop_table('staff_users')
    op.drop_index(op.f('ix_products_name'), table_name='products')
    op.drop_table('products')
    op.drop_table('patients')
    op.drop_table('domains')
    op.drop_index('ix_audit_logs_target', table_name='audit_logs')
    op.drop_index(op.f('ix_audit_logs_created_at'), table_name='audit_logs')
    op.drop_table('audit_logs')
