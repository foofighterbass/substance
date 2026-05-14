import uuid

import structlog
from arq.connections import ArqRedis, create_pool
from arq.connections import RedisSettings
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from src.api.deps import require_internal_token
from src.api.schemas import GenerationCreateIn, GenerationOut, GenerationResultOut
from src.shared import s3 as s3_client
from src.shared.config import get_settings
from src.shared.db import DbSession
from src.shared.models.generation import GenerationJob, JobStatus
from src.shared.models.upload import FaceUpload
from src.shared.models.user import User, UserQuota

log = structlog.get_logger(__name__)

router = APIRouter(
    prefix="/v1/generations",
    tags=["generations"],
    dependencies=[Depends(require_internal_token)],
)


async def _arq_pool() -> ArqRedis:
    settings = get_settings()
    return await create_pool(RedisSettings.from_dsn(str(settings.arq_redis_url or settings.redis_url)))


@router.post("", response_model=GenerationOut, status_code=201)
async def create_generation(payload: GenerationCreateIn, session: DbSession) -> GenerationOut:
    user = (await session.execute(select(User).where(User.id == payload.user_id))).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")
    if user.consent_biometric_at is None:
        raise HTTPException(status_code=403, detail="biometric consent required")

    upload = (
        await session.execute(select(FaceUpload).where(FaceUpload.id == payload.face_upload_id))
    ).scalar_one_or_none()
    if upload is None:
        raise HTTPException(status_code=404, detail="face_upload not found")
    if upload.user_id != payload.user_id:
        raise HTTPException(status_code=403, detail="face_upload does not belong to user")
    if upload.deleted_at is not None:
        raise HTTPException(status_code=410, detail="face_upload already expired")

    # --- quota check: SELECT FOR UPDATE → atomic decrement ---
    quota = (
        await session.execute(
            select(UserQuota)
            .where(UserQuota.user_id == payload.user_id)
            .with_for_update()
        )
    ).scalar_one_or_none()

    if quota is None or quota.generations_balance < 1:
        raise HTTPException(status_code=402, detail="no credits")

    quota.generations_balance -= 1
    await session.flush()
    new_balance = quota.generations_balance
    log.info("quota_decremented", user_id=payload.user_id, new_balance=new_balance)

    prompt_spec: dict = {
        "archetype": payload.archetype,
        "n_images": payload.n_images,
        "overrides": payload.prompt_overrides or {},
    }

    job = GenerationJob(
        id=uuid.uuid4(),
        user_id=payload.user_id,
        face_upload_id=payload.face_upload_id,
        prompt_spec=prompt_spec,
        status=JobStatus.queued,
    )
    session.add(job)
    await session.flush()

    pool = await _arq_pool()
    try:
        await pool.enqueue_job("generate_images_task", str(job.id))
    finally:
        await pool.close()

    return GenerationOut(
        id=job.id,
        user_id=job.user_id,
        status=job.status.value,
        provider=None,
        model_id=None,
        cost_usd=None,
        created_at=job.created_at,
        started_at=None,
        finished_at=None,
        error=None,
        results=[],
        credits_balance=new_balance,
    )


@router.get("/{job_id}", response_model=GenerationOut)
async def get_generation(job_id: uuid.UUID, session: DbSession) -> GenerationOut:
    result = await session.execute(
        select(GenerationJob)
        .where(GenerationJob.id == job_id)
        .options(selectinload(GenerationJob.results))
    )
    job = result.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=404, detail="generation not found")

    settings = get_settings()
    out_results: list[GenerationResultOut] = []
    for r in job.results:
        presigned = await s3_client.generate_presigned_url(
            r.s3_key, bucket=settings.s3_bucket_results
        )
        out_results.append(
            GenerationResultOut(
                id=r.id,
                s3_key=r.s3_key,
                presigned_url=presigned,
                width=r.width,
                height=r.height,
            )
        )

    return GenerationOut(
        id=job.id,
        user_id=job.user_id,
        status=job.status.value,
        provider=job.provider,
        model_id=job.model_id,
        cost_usd=float(job.cost_usd) if job.cost_usd is not None else None,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
        error=job.error,
        results=out_results,
    )
