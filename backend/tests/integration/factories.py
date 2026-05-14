"""
factory-boy factories for integration test data.
All factories use SQLAlchemy ORM objects directly — no factory_boy SQLAlchemy integration
to avoid coupling to a specific session. Helpers accept a session and persist + flush.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from src.shared.models.generation import GenerationJob, GenerationResult, JobStatus
from src.shared.models.payment import Payment
from src.shared.models.upload import FaceUpload, UploadSource
from src.shared.models.user import User, UserQuota


# ---------------------------------------------------------------------------
# User + UserQuota
# ---------------------------------------------------------------------------


async def make_user(
    session,
    *,
    telegram_id: int | None = None,
    username: str | None = "testuser",
    first_name: str | None = "Test",
    consent_biometric: bool = True,
    balance: int = 0,
) -> User:
    telegram_id = telegram_id or int(uuid.uuid4().int % 10**9)
    user = User(
        telegram_id=telegram_id,
        username=username,
        first_name=first_name,
        consent_biometric_at=datetime.now(timezone.utc) if consent_biometric else None,
    )
    session.add(user)
    await session.flush()

    quota = UserQuota(user_id=user.id, generations_balance=balance)
    session.add(quota)
    await session.flush()

    return user


# ---------------------------------------------------------------------------
# FaceUpload
# ---------------------------------------------------------------------------


async def make_face_upload(
    session,
    *,
    user: User,
    s3_key: str | None = None,
    content_type: str = "image/jpeg",
    source: UploadSource = UploadSource.photo,
    expires_in_seconds: int = 3600,
    expired: bool = False,
    deleted: bool = False,
) -> FaceUpload:
    upload_id = uuid.uuid4()
    s3_key = s3_key or f"faces/{user.id}/{upload_id}.jpg"
    now = datetime.now(timezone.utc)

    if expired:
        expires_at = now - timedelta(seconds=10)
    else:
        expires_at = now + timedelta(seconds=expires_in_seconds)

    upload = FaceUpload(
        id=upload_id,
        user_id=user.id,
        s3_key=s3_key,
        content_type=content_type,
        source=source,
        received_at=now,
        expires_at=expires_at,
        deleted_at=now if deleted else None,
    )
    session.add(upload)
    await session.flush()
    return upload


# ---------------------------------------------------------------------------
# GenerationJob
# ---------------------------------------------------------------------------


async def make_generation_job(
    session,
    *,
    user: User,
    face_upload: FaceUpload,
    status: JobStatus = JobStatus.queued,
    archetype: str = "student",
) -> GenerationJob:
    job = GenerationJob(
        id=uuid.uuid4(),
        user_id=user.id,
        face_upload_id=face_upload.id,
        prompt_spec={"archetype": archetype, "n_images": 4, "overrides": {}},
        status=status,
    )
    session.add(job)
    await session.flush()
    return job


# ---------------------------------------------------------------------------
# GenerationResult
# ---------------------------------------------------------------------------


async def make_generation_result(
    session,
    *,
    job: GenerationJob,
    s3_key: str | None = None,
) -> GenerationResult:
    result_id = uuid.uuid4()
    s3_key = s3_key or f"results/{job.user_id}/{job.id}/{result_id}.jpg"
    result = GenerationResult(
        id=result_id,
        job_id=job.id,
        s3_key=s3_key,
        width=768,
        height=1024,
        seed=42,
        metadata_={"stub": True},
    )
    session.add(result)
    await session.flush()
    return result


# ---------------------------------------------------------------------------
# Payment
# ---------------------------------------------------------------------------


async def make_payment(
    session,
    *,
    user: User,
    package_id: str = "standard",
    amount_stars: int = 200,
    status: str = "confirmed",
    charge_id: str | None = None,
) -> Payment:
    payment = Payment(
        id=uuid.uuid4(),
        user_id=user.id,
        provider="stars",
        telegram_payment_charge_id=charge_id or f"charge_{uuid.uuid4().hex}",
        amount_stars=amount_stars,
        package_id=package_id,
        status=status,
    )
    session.add(payment)
    await session.flush()
    return payment


# ---------------------------------------------------------------------------
# AdminUser
# ---------------------------------------------------------------------------


async def make_admin_user(session, *, email: str = "admin@test.com", password: str = "secret") -> Any:
    from src.api.security import hash_password
    from src.shared.models.admin import AdminUser

    admin = AdminUser(email=email, password_hash=hash_password(password))
    session.add(admin)
    await session.flush()
    return admin
