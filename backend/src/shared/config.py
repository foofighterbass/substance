from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, RedisDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # App
    app_env: Literal["development", "staging", "production"] = "development"
    debug: bool = False

    # Auth
    backend_internal_token: str = Field(..., description="Shared secret for bot→backend calls")
    admin_jwt_secret: str = Field(..., description="Secret for admin JWT signing")
    admin_jwt_algorithm: str = "HS256"
    admin_jwt_expire_minutes: int = 60

    # Database
    database_url: PostgresDsn = Field(..., description="asyncpg DSN, e.g. postgresql+asyncpg://...")
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_echo: bool = False

    # Redis
    redis_url: RedisDsn = Field(..., description="redis://...")

    # S3 / MinIO
    s3_endpoint_url: str = Field(..., description="https://s3.amazonaws.com or MinIO URL")
    s3_access_key_id: str
    s3_secret_access_key: str
    s3_bucket_uploads: str = "uploads"
    s3_bucket_results: str = "results"
    s3_region: str = "us-east-1"
    s3_presigned_url_ttl: int = 3600  # seconds
    s3_server_side_encryption: str = ""  # "AES256" | "aws:kms" | "" (off for MinIO dev)

    # Image generation
    image_gen_primary: Literal["fal", "replicate"] = "fal"
    fal_api_key: str = ""
    replicate_api_token: str = ""

    # Face upload retention (seconds)
    face_upload_ttl_seconds: int = 3600  # 1 hour for MVP

    # Free trial credits granted on first upsert (0 = disabled)
    free_trial_credits: int = 0

    # ARQ / worker
    arq_redis_url: RedisDsn | None = None

    @field_validator("arq_redis_url", mode="before")
    @classmethod
    def default_arq_redis(cls, v: str | None, info) -> str | None:
        if v is None:
            return str(info.data.get("redis_url", ""))
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
