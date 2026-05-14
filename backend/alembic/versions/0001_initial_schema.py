"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-05-14

Raw SQL migration. One statement per op.execute() — asyncpg's prepared
statement protocol does not handle multi-statement SQL strings.
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_UPGRADE_STATEMENTS = [
    "CREATE TYPE upload_source_enum AS ENUM ('video_note', 'photo')",
    "CREATE TYPE job_status_enum AS ENUM ('queued', 'processing', 'succeeded', 'failed', 'nsfw_rejected')",
    """
    CREATE TABLE users (
        id BIGSERIAL PRIMARY KEY,
        telegram_id BIGINT NOT NULL UNIQUE,
        username VARCHAR(64),
        first_name VARCHAR(128),
        language_code VARCHAR(8),
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        deleted_at TIMESTAMPTZ,
        consent_biometric_at TIMESTAMPTZ
    )
    """,
    "CREATE INDEX ix_users_telegram_id ON users (telegram_id)",
    """
    CREATE TABLE user_quota (
        user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE RESTRICT,
        generations_balance INTEGER NOT NULL DEFAULT 0,
        refilled_at TIMESTAMPTZ
    )
    """,
    """
    CREATE TABLE admin_users (
        id SERIAL PRIMARY KEY,
        email VARCHAR(256) NOT NULL UNIQUE,
        password_hash VARCHAR(256) NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        last_login_at TIMESTAMPTZ
    )
    """,
    """
    CREATE TABLE face_uploads (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
        s3_key VARCHAR(512) NOT NULL,
        content_type VARCHAR(64) NOT NULL,
        source upload_source_enum NOT NULL,
        received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        expires_at TIMESTAMPTZ NOT NULL,
        deleted_at TIMESTAMPTZ
    )
    """,
    "CREATE INDEX ix_face_uploads_user_id ON face_uploads (user_id)",
    "CREATE INDEX ix_face_uploads_expires_at ON face_uploads (expires_at)",
    """
    CREATE TABLE generation_jobs (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
        face_upload_id UUID NOT NULL REFERENCES face_uploads(id) ON DELETE RESTRICT,
        prompt_spec JSONB NOT NULL DEFAULT '{}'::jsonb,
        provider VARCHAR(64),
        model_id VARCHAR(128),
        status job_status_enum NOT NULL DEFAULT 'queued',
        cost_usd NUMERIC(10, 4),
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        started_at TIMESTAMPTZ,
        finished_at TIMESTAMPTZ,
        error TEXT
    )
    """,
    "CREATE INDEX ix_generation_jobs_user_id ON generation_jobs (user_id)",
    "CREATE INDEX ix_generation_jobs_status ON generation_jobs (status)",
    """
    CREATE TABLE generation_results (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        job_id UUID NOT NULL REFERENCES generation_jobs(id) ON DELETE RESTRICT,
        s3_key VARCHAR(512) NOT NULL,
        width INTEGER,
        height INTEGER,
        seed INTEGER,
        metadata JSONB NOT NULL DEFAULT '{}'::jsonb
    )
    """,
    "CREATE INDEX ix_generation_results_job_id ON generation_results (job_id)",
    """
    CREATE TABLE bio_generations (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
        archetype TEXT,
        inputs JSONB NOT NULL DEFAULT '{}'::jsonb,
        output_text TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX ix_bio_generations_user_id ON bio_generations (user_id)",
    """
    CREATE TABLE payments (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
        provider VARCHAR(32) NOT NULL DEFAULT 'stars',
        telegram_payment_charge_id VARCHAR(256) UNIQUE,
        amount_stars INTEGER,
        package_id VARCHAR(128),
        status VARCHAR(32) NOT NULL DEFAULT 'pending',
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX ix_payments_user_id ON payments (user_id)",
]


_DOWNGRADE_STATEMENTS = [
    "DROP TABLE IF EXISTS payments",
    "DROP TABLE IF EXISTS bio_generations",
    "DROP TABLE IF EXISTS generation_results",
    "DROP TABLE IF EXISTS generation_jobs",
    "DROP TABLE IF EXISTS face_uploads",
    "DROP TABLE IF EXISTS admin_users",
    "DROP TABLE IF EXISTS user_quota",
    "DROP TABLE IF EXISTS users",
    "DROP TYPE IF EXISTS job_status_enum",
    "DROP TYPE IF EXISTS upload_source_enum",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
