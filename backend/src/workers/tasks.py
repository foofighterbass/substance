"""
ARQ task functions. Each function receives `ctx` as first argument (ARQ convention).
All DB and S3 operations are async.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update

from src.integrations.image_gen.base import GenerationRequest, ImageGenError
from src.integrations.image_gen.factory import get_image_gen_provider
from src.shared.db import get_sessionmaker
from src.shared.logging import get_logger
from src.shared.models.generation import GenerationJob, GenerationResult, JobStatus
from src.shared.models.upload import FaceUpload
from src.shared.models.user import User
from src.shared import s3 as s3_client
from src.shared.redis_client import publish_bot_notification
from src.shared.config import get_settings

logger = get_logger(__name__)


async def generate_images_task(ctx: dict, job_id: str) -> None:
    """
    Main image generation task.
    1. Load job + face_upload from DB.
    2. Download face bytes from S3.
    3. Call provider (stub on MVP).
    4. Upload results to S3, insert GenerationResult rows.
    5. Mark job succeeded / failed.
    6. Schedule face deletion immediately after generation (biometric retention).
    7. Notify bot via Redis pubsub.
    """
    log = logger.bind(job_id=job_id)
    log.info("generate_images_task.start")

    session_factory = get_sessionmaker()
    settings = get_settings()

    async with session_factory() as session:
        result = await session.execute(
            select(GenerationJob).where(GenerationJob.id == uuid.UUID(job_id))
        )
        job: GenerationJob | None = result.scalar_one_or_none()
        if job is None:
            log.error("generate_images_task.job_not_found")
            return

        if job.status not in (JobStatus.queued, JobStatus.processing):
            log.warning("generate_images_task.skip_non_queued", status=job.status)
            return

        await session.execute(
            update(GenerationJob)
            .where(GenerationJob.id == job.id)
            .values(status=JobStatus.processing, started_at=datetime.now(timezone.utc))
        )
        await session.commit()

        upload_result = await session.execute(
            select(FaceUpload).where(FaceUpload.id == job.face_upload_id)
        )
        face_upload: FaceUpload | None = upload_result.scalar_one_or_none()

    if face_upload is None:
        log.error("generate_images_task.face_upload_not_found", face_upload_id=str(job.face_upload_id))
        await _mark_failed(job.id, "face_upload_not_found")
        return

    try:
        face_bytes = await s3_client.download_bytes(
            face_upload.s3_key, bucket=settings.s3_bucket_uploads
        )
    except Exception as exc:
        log.error("generate_images_task.s3_download_error", error=str(exc))
        await _mark_failed(job.id, f"s3_download_error: {exc}")
        return

    prompt_spec = job.prompt_spec or {}
    request = GenerationRequest(
        job_id=job.id,
        face_image_bytes=face_bytes,
        face_content_type=face_upload.content_type,
        prompt=prompt_spec.get("prompt", "professional dating profile photo, natural lighting"),
        negative_prompt=prompt_spec.get("negative_prompt", ""),
        n_images=prompt_spec.get("n_images", 1),
        extra_params=prompt_spec.get("extra_params", {}),
    )

    provider = get_image_gen_provider()
    try:
        response = await provider.generate(request)
    except ImageGenError as exc:
        log.error("generate_images_task.provider_error", error=str(exc), provider=exc.provider)
        await _mark_failed(job.id, str(exc))
        return
    except Exception as exc:
        log.error("generate_images_task.unexpected_error", error=str(exc))
        await _mark_failed(job.id, str(exc))
        return

    async with session_factory() as session:
        for img in response.images:
            result_id = uuid.uuid4()
            result_key = f"results/{job.user_id}/{job.id}/{result_id}.jpg"
            await s3_client.upload_bytes(
                key=result_key,
                data=img.image_bytes,
                bucket=settings.s3_bucket_results,
                content_type=img.content_type,
            )
            gen_result = GenerationResult(
                id=result_id,
                job_id=job.id,
                s3_key=result_key,
                width=img.width,
                height=img.height,
                seed=img.seed,
                metadata_=img.provider_metadata,
            )
            session.add(gen_result)

        await session.execute(
            update(GenerationJob)
            .where(GenerationJob.id == job.id)
            .values(
                status=JobStatus.succeeded,
                finished_at=datetime.now(timezone.utc),
                cost_usd=response.cost_usd,
                provider=response.provider,
                model_id=response.model_id,
            )
        )
        await session.commit()

    log.info("generate_images_task.succeeded", n_images=len(response.images))

    # Delete face bytes immediately after generation — biometric retention rule
    await _delete_face_upload(face_upload.id, face_upload.s3_key)

    telegram_id = await _resolve_telegram_id(job.user_id)
    if telegram_id is not None:
        await publish_bot_notification(
            telegram_id=telegram_id, job_id=str(job.id), status="succeeded"
        )


async def _mark_failed(job_id: uuid.UUID, error: str) -> None:
    async with get_sessionmaker()() as session:
        await session.execute(
            update(GenerationJob)
            .where(GenerationJob.id == job_id)
            .values(
                status=JobStatus.failed,
                finished_at=datetime.now(timezone.utc),
                error=error[:2000],
            )
        )
        await session.commit()

        result = await session.execute(
            select(GenerationJob.user_id).where(GenerationJob.id == job_id)
        )
        user_id = result.scalar_one_or_none()

    if user_id is not None:
        telegram_id = await _resolve_telegram_id(user_id)
        if telegram_id is not None:
            await publish_bot_notification(
                telegram_id=telegram_id, job_id=str(job_id), status="failed"
            )


async def _resolve_telegram_id(user_id: int) -> int | None:
    async with get_sessionmaker()() as session:
        result = await session.execute(select(User.telegram_id).where(User.id == user_id))
        return result.scalar_one_or_none()


async def _delete_face_upload(upload_id: uuid.UUID, s3_key: str) -> None:
    settings = get_settings()
    log = logger.bind(upload_id=str(upload_id))
    try:
        await s3_client.delete_object(s3_key, bucket=settings.s3_bucket_uploads)
    except Exception as exc:
        log.error("face_delete.s3_error", error=str(exc))
        return

    async with get_sessionmaker()() as session:
        await session.execute(
            update(FaceUpload)
            .where(FaceUpload.id == upload_id)
            .values(deleted_at=datetime.now(timezone.utc))
        )
        await session.commit()
    log.info("face_delete.done")


async def cleanup_expired_faces_task(ctx: dict) -> None:
    """
    Cron task: delete all face_uploads where expires_at < now() and deleted_at is NULL.
    """
    from sqlalchemy import and_

    settings = get_settings()
    now = datetime.now(timezone.utc)
    log = logger.bind(task="cleanup_expired_faces")
    log.info("cleanup_expired_faces.start")

    async with get_sessionmaker()() as session:
        result = await session.execute(
            select(FaceUpload).where(
                and_(
                    FaceUpload.expires_at < now,
                    FaceUpload.deleted_at.is_(None),
                )
            )
        )
        expired = result.scalars().all()

    log.info("cleanup_expired_faces.found", count=len(expired))
    for upload in expired:
        await _delete_face_upload(upload.id, upload.s3_key)

    log.info("cleanup_expired_faces.done", deleted=len(expired))


async def notify_bot_task(ctx: dict, telegram_id: int, job_id: str, status: str) -> None:
    """Publish a notification to bot:notify Redis channel."""
    await publish_bot_notification(telegram_id=telegram_id, job_id=job_id, status=status)
    logger.info("notify_bot_task.published", job_id=job_id, status=status)
