"""
Integration tests for biometric data retention mechanics:
- cleanup_expired_faces_task deletes expired face uploads from S3 + sets deleted_at
- generate_images_task deletes face upload immediately after successful generation
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import select

from src.shared.models.upload import FaceUpload
from tests.integration.factories import (
    make_face_upload,
    make_generation_job,
    make_user,
)

pytestmark = pytest.mark.integration

_STUB_JPEG = (
    b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    b"\xff\xd9"
)


async def _put_s3_object(settings, key: str, bucket: str = "uploads") -> None:
    import aioboto3

    boto_session = aioboto3.Session(
        aws_access_key_id=settings.s3_access_key_id,
        aws_secret_access_key=settings.s3_secret_access_key,
    )
    async with boto_session.client(
        "s3", endpoint_url=settings.s3_endpoint_url, region_name="us-east-1"
    ) as s3:
        await s3.put_object(Bucket=bucket, Key=key, Body=_STUB_JPEG, ContentType="image/jpeg")


async def _object_exists(settings, key: str, bucket: str = "uploads") -> bool:
    import aioboto3
    from botocore.exceptions import ClientError

    boto_session = aioboto3.Session(
        aws_access_key_id=settings.s3_access_key_id,
        aws_secret_access_key=settings.s3_secret_access_key,
    )
    async with boto_session.client(
        "s3", endpoint_url=settings.s3_endpoint_url, region_name="us-east-1"
    ) as s3:
        try:
            await s3.head_object(Bucket=bucket, Key=key)
            return True
        except ClientError:
            return False


# ---------------------------------------------------------------------------
# cleanup_expired_faces_task: deletes expired uploads
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cleanup_expired_faces_deletes_s3_object_and_sets_deleted_at(
    app_env, db_session
) -> None:
    """
    Create a FaceUpload with expires_at in the past.
    Run cleanup_expired_faces_task.
    S3 object must be gone and deleted_at must be set.
    """
    from src.shared.config import get_settings
    from src.workers.tasks import cleanup_expired_faces_task

    settings = get_settings()
    user = await make_user(db_session, telegram_id=500001)
    upload_id = uuid.uuid4()
    s3_key = f"faces/{user.id}/{upload_id}.jpg"

    # Put actual object in MinIO
    await _put_s3_object(settings, s3_key)
    assert await _object_exists(settings, s3_key)

    # Create expired DB record
    face = await make_face_upload(
        db_session, user=user, s3_key=s3_key, expired=True
    )
    await db_session.commit()

    # Run the cron task
    await cleanup_expired_faces_task(ctx={})

    # Check S3 object is gone
    assert not await _object_exists(settings, s3_key)

    # Check DB record has deleted_at set
    refreshed = (
        await db_session.execute(select(FaceUpload).where(FaceUpload.id == face.id))
    ).scalar_one()
    assert refreshed.deleted_at is not None


@pytest.mark.asyncio
async def test_cleanup_does_not_touch_non_expired_uploads(
    app_env, db_session
) -> None:
    """Uploads with expires_at in the future must not be touched by cleanup."""
    from src.shared.config import get_settings
    from src.workers.tasks import cleanup_expired_faces_task

    settings = get_settings()
    user = await make_user(db_session, telegram_id=500002)
    upload_id = uuid.uuid4()
    s3_key = f"faces/{user.id}/{upload_id}.jpg"

    await _put_s3_object(settings, s3_key)
    face = await make_face_upload(db_session, user=user, s3_key=s3_key, expired=False)
    await db_session.commit()

    await cleanup_expired_faces_task(ctx={})

    assert await _object_exists(settings, s3_key)
    refreshed = (
        await db_session.execute(select(FaceUpload).where(FaceUpload.id == face.id))
    ).scalar_one()
    assert refreshed.deleted_at is None


# ---------------------------------------------------------------------------
# generate_images_task: deletes face upload immediately on success
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_generate_images_task_deletes_face_upload_on_success(
    app_env, db_session
) -> None:
    """
    After generate_images_task succeeds, the face_upload S3 object and
    DB deleted_at must be set (biometric retention rule).
    """
    from src.shared.config import get_settings
    from src.shared.models.generation import GenerationJob, JobStatus
    from src.workers.tasks import generate_images_task

    settings = get_settings()
    user = await make_user(db_session, telegram_id=500003, balance=1)
    upload_id = uuid.uuid4()
    face_s3_key = f"faces/{user.id}/{upload_id}.jpg"

    await _put_s3_object(settings, face_s3_key)
    face = await make_face_upload(db_session, user=user, s3_key=face_s3_key)
    job = await make_generation_job(db_session, user=user, face_upload=face)
    await db_session.commit()

    # Patch Redis publish to avoid needing Redis
    with patch(
        "src.workers.tasks.publish_bot_notification", new_callable=AsyncMock
    ) as mock_notify:
        await generate_images_task(ctx={}, job_id=str(job.id))

    # Face S3 object must be deleted
    assert not await _object_exists(settings, face_s3_key)

    # DB deleted_at must be set
    refreshed_face = (
        await db_session.execute(select(FaceUpload).where(FaceUpload.id == face.id))
    ).scalar_one()
    assert refreshed_face.deleted_at is not None

    # Job must be marked succeeded
    refreshed_job = (
        await db_session.execute(select(GenerationJob).where(GenerationJob.id == job.id))
    ).scalar_one()
    assert refreshed_job.status == JobStatus.succeeded

    # Bot notification was published
    mock_notify.assert_called_once()
    call_kwargs = mock_notify.call_args.kwargs
    assert call_kwargs["status"] == "succeeded"
