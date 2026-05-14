from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class UserUpsertIn(BaseModel):
    telegram_id: int
    username: str | None = None
    first_name: str | None = None
    language_code: str | None = None
    consent_biometric: bool = False


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    telegram_id: int
    username: str | None
    first_name: str | None
    language_code: str | None
    consent_biometric_at: datetime | None
    created_at: datetime


class FaceUploadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: int
    source: str
    content_type: str
    expires_at: datetime
    received_at: datetime


class GenerationCreateIn(BaseModel):
    user_id: int
    face_upload_id: UUID
    archetype: str | None = None
    n_images: int = Field(default=4, ge=1, le=8)
    prompt_overrides: dict | None = None


class GenerationResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    s3_key: str
    presigned_url: str | None = None
    width: int | None
    height: int | None


class GenerationOut(BaseModel):
    id: UUID
    user_id: int
    status: str
    provider: str | None
    model_id: str | None
    cost_usd: float | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    error: str | None
    results: list[GenerationResultOut]
    credits_balance: int | None = None


class BioGenerateIn(BaseModel):
    user_id: int
    archetype: str | None = None
    inputs: dict


class BioGenerateOut(BaseModel):
    id: UUID
    text: str


class AdminLoginIn(BaseModel):
    email: str
    password: str


class AdminTokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class AdminUserListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    telegram_id: int
    username: str | None
    first_name: str | None
    created_at: datetime
    consent_biometric_at: datetime | None
    generations_balance: int = 0


class AdminGenerationItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: int
    status: str
    provider: str | None
    cost_usd: float | None
    created_at: datetime
    finished_at: datetime | None


class AdminStatsOut(BaseModel):
    total_users: int
    new_users_24h: int
    generations_total: int
    generations_24h: int
    generations_succeeded_24h: int
    generations_failed_24h: int
    revenue_stars_24h: int
    cost_usd_24h: float


# ---------------------------------------------------------------------------
# Payments
# ---------------------------------------------------------------------------


class PaymentRecordIn(BaseModel):
    user_id: int
    telegram_payment_charge_id: str
    amount_stars: int = Field(..., ge=1)
    package_id: str


class PaymentRecordOut(BaseModel):
    payment_id: UUID
    granted_credits: int
    new_balance: int


class AdminPaymentItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: int
    provider: str
    telegram_payment_charge_id: str | None
    amount_stars: int | None
    package_id: str | None
    status: str
    created_at: datetime


class UserQuotaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    generations_balance: int
