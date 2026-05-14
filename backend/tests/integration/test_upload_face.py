"""
Integration tests for POST /v1/uploads/face.
Uses real Postgres + MinIO (via testcontainers).
"""

from __future__ import annotations

import io

import pytest

from tests.integration.factories import make_user

pytestmark = pytest.mark.integration

# Minimal valid JPEG bytes (won't be read by server logic — just checked for size/type)
_TINY_JPEG = (
    b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    b"\xff\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t"
    b"\xff\xd9"
)


async def _upsert_user(client, internal_headers, *, tg_id: int, consent: bool = True) -> int:
    resp = await client.post(
        "/v1/users/upsert",
        headers=internal_headers,
        json={"telegram_id": tg_id, "consent_biometric": consent},
    )
    assert resp.status_code == 200
    return resp.json()["id"]


# ---------------------------------------------------------------------------
# 403 without biometric consent
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_upload_face_403_without_consent(async_client, internal_headers) -> None:
    user_id = await _upsert_user(
        async_client, internal_headers, tg_id=200001, consent=False
    )

    resp = await async_client.post(
        "/v1/uploads/face",
        headers={"X-Internal-Token": "test-internal-token"},
        data={"user_id": str(user_id), "source": "photo"},
        files={"file": ("face.jpg", io.BytesIO(_TINY_JPEG), "image/jpeg")},
    )
    assert resp.status_code == 403
    assert "consent" in resp.json()["detail"].lower()


# ---------------------------------------------------------------------------
# Happy path: record in DB + object in MinIO + correct expires_at
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_upload_face_happy_path(
    async_client, internal_headers, db_session
) -> None:
    """
    After a successful upload:
    - response is 201 with a face_upload id
    - record exists in DB
    - S3 object is reachable (MinIO head_object succeeds)
    - expires_at is in the future (TTL applied)
    """
    import uuid
    from datetime import timezone
    from datetime import datetime

    import aioboto3
    from botocore.config import Config
    from sqlalchemy import select

    from src.shared.config import get_settings
    from src.shared.models.upload import FaceUpload

    user_id = await _upsert_user(async_client, internal_headers, tg_id=200002, consent=True)

    resp = await async_client.post(
        "/v1/uploads/face",
        headers={"X-Internal-Token": "test-internal-token"},
        data={"user_id": str(user_id), "source": "photo"},
        files={"file": ("face.jpg", io.BytesIO(_TINY_JPEG), "image/jpeg")},
    )
    assert resp.status_code == 201
    body = resp.json()
    upload_id = body["id"]
    assert uuid.UUID(upload_id)  # valid UUID
    assert body["content_type"] == "image/jpeg"

    # Verify expires_at is in the future
    expires_at = datetime.fromisoformat(body["expires_at"])
    assert expires_at > datetime.now(timezone.utc)

    # Verify DB record
    result = await db_session.execute(
        select(FaceUpload).where(FaceUpload.id == uuid.UUID(upload_id))
    )
    db_record = result.scalar_one_or_none()
    assert db_record is not None
    assert db_record.user_id == user_id
    assert db_record.deleted_at is None

    # Verify S3 object exists
    settings = get_settings()
    boto_session = aioboto3.Session(
        aws_access_key_id=settings.s3_access_key_id,
        aws_secret_access_key=settings.s3_secret_access_key,
    )
    async with boto_session.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        region_name="us-east-1",
    ) as s3:
        head = await s3.head_object(Bucket="uploads", Key=db_record.s3_key)
        assert head["ResponseMetadata"]["HTTPStatusCode"] == 200


# ---------------------------------------------------------------------------
# 413 for oversized file
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_upload_face_413_too_large(async_client, internal_headers) -> None:
    user_id = await _upsert_user(async_client, internal_headers, tg_id=200003, consent=True)

    # 21 MB > 20 MB limit
    big_data = b"x" * (21 * 1024 * 1024)
    resp = await async_client.post(
        "/v1/uploads/face",
        headers={"X-Internal-Token": "test-internal-token"},
        data={"user_id": str(user_id), "source": "photo"},
        files={"file": ("big.jpg", io.BytesIO(big_data), "image/jpeg")},
    )
    assert resp.status_code == 413


# ---------------------------------------------------------------------------
# 415 for unsupported content type
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_upload_face_415_wrong_content_type(async_client, internal_headers) -> None:
    user_id = await _upsert_user(async_client, internal_headers, tg_id=200004, consent=True)

    resp = await async_client.post(
        "/v1/uploads/face",
        headers={"X-Internal-Token": "test-internal-token"},
        data={"user_id": str(user_id), "source": "photo"},
        files={"file": ("face.gif", io.BytesIO(b"GIF89a\x00"), "image/gif")},
    )
    assert resp.status_code == 415
    assert "unsupported" in resp.json()["detail"].lower()
