"""
Integration tests for generation flow.
Real Postgres + MinIO. ARQ pool is monkeypatched to avoid needing a real Redis queue.
The stub FalProvider (no API key) returns placeholder images.
"""

from __future__ import annotations

import io
import uuid
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select

from tests.integration.factories import make_face_upload, make_generation_result, make_user

pytestmark = pytest.mark.integration

_TINY_JPEG = (
    b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    b"\xff\xdb\x00C\x00"
    b"\xff\xd9"
)


@pytest.fixture(autouse=True)
def patch_arq(monkeypatch):
    """Prevent real Redis/ARQ calls in generation tests."""
    from src.api.routers import generations as gen_module

    async def fake_arq_pool():
        pool = AsyncMock()
        pool.enqueue_job = AsyncMock(return_value=None)
        pool.close = AsyncMock()
        return pool

    monkeypatch.setattr(gen_module, "_arq_pool", fake_arq_pool)


# ---------------------------------------------------------------------------
# 402 when balance is 0
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_generation_402_no_credits(
    async_client, db_session, internal_headers
) -> None:
    user = await make_user(db_session, telegram_id=300001, balance=0)
    face = await make_face_upload(db_session, user=user)

    resp = await async_client.post(
        "/v1/generations",
        headers=internal_headers,
        json={
            "user_id": user.id,
            "face_upload_id": str(face.id),
            "archetype": "student",
        },
    )
    assert resp.status_code == 402
    assert resp.json()["detail"] == "no credits"


# ---------------------------------------------------------------------------
# 201 when balance >= 1; balance decremented; job created as queued
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_generation_201_decrements_balance(
    async_client, db_session, internal_headers
) -> None:
    from src.shared.models.generation import GenerationJob, JobStatus
    from src.shared.models.user import UserQuota

    user = await make_user(db_session, telegram_id=300002, balance=3)
    face = await make_face_upload(db_session, user=user)

    resp = await async_client.post(
        "/v1/generations",
        headers=internal_headers,
        json={
            "user_id": user.id,
            "face_upload_id": str(face.id),
            "archetype": "corporate",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "queued"
    assert body["credits_balance"] == 2

    job_id = uuid.UUID(body["id"])

    # Verify DB state
    quota = (
        await db_session.execute(
            select(UserQuota).where(UserQuota.user_id == user.id)
        )
    ).scalar_one()
    assert quota.generations_balance == 2

    job = (
        await db_session.execute(
            select(GenerationJob).where(GenerationJob.id == job_id)
        )
    ).scalar_one()
    assert job.status == JobStatus.queued
    assert job.user_id == user.id


# ---------------------------------------------------------------------------
# GET /generations/{id} returns presigned_urls after task completes
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_generation_returns_presigned_urls(
    async_client, db_session, internal_headers
) -> None:
    from src.shared.models.generation import GenerationJob, JobStatus

    user = await make_user(db_session, telegram_id=300003, balance=1)
    face = await make_face_upload(db_session, user=user)

    # Create job via API
    create_resp = await async_client.post(
        "/v1/generations",
        headers=internal_headers,
        json={"user_id": user.id, "face_upload_id": str(face.id)},
    )
    assert create_resp.status_code == 201
    job_id = create_resp.json()["id"]

    # Simulate task completion: update status + add result row
    import aioboto3
    from src.shared.config import get_settings

    settings = get_settings()
    result_key = f"results/{user.id}/{job_id}/img.jpg"

    boto_session = aioboto3.Session(
        aws_access_key_id=settings.s3_access_key_id,
        aws_secret_access_key=settings.s3_secret_access_key,
    )
    async with boto_session.client(
        "s3", endpoint_url=settings.s3_endpoint_url, region_name="us-east-1"
    ) as s3:
        await s3.put_object(Bucket="results", Key=result_key, Body=_TINY_JPEG, ContentType="image/jpeg")

    result_row = await make_generation_result(
        db_session,
        job=await db_session.get(GenerationJob, uuid.UUID(job_id)),
        s3_key=result_key,
    )

    # Mark job as succeeded
    job = await db_session.get(GenerationJob, uuid.UUID(job_id))
    job.status = JobStatus.succeeded
    await db_session.flush()

    # GET should return presigned URLs
    get_resp = await async_client.get(f"/v1/generations/{job_id}", headers=internal_headers)
    assert get_resp.status_code == 200
    body = get_resp.json()
    assert body["status"] == "succeeded"
    assert len(body["results"]) == 1
    assert body["results"][0]["presigned_url"] is not None
    assert result_key in body["results"][0]["s3_key"]
