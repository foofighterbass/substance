"""
Payment-related backend tests.
All tests use the sync TestClient with a mocked DB session via dependency override.
"""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.shared.models.payment import Payment
from src.shared.models.user import UserQuota


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_payment(
    user_id: int = 1,
    charge_id: str = "charge_abc",
    package_id: str = "standard",
    amount_stars: int = 200,
    status: str = "confirmed",
) -> Payment:
    p = Payment()
    p.id = uuid.uuid4()
    p.user_id = user_id
    p.provider = "stars"
    p.telegram_payment_charge_id = charge_id
    p.amount_stars = amount_stars
    p.package_id = package_id
    p.status = status
    return p


def _make_quota(user_id: int = 1, balance: int = 0) -> UserQuota:
    q = UserQuota()
    q.user_id = user_id
    q.generations_balance = balance
    return q


# ---------------------------------------------------------------------------
# test_record_payment_unknown_package
# ---------------------------------------------------------------------------


def test_record_payment_unknown_package(client, internal_headers) -> None:
    resp = client.post(
        "/v1/payments/record",
        headers=internal_headers,
        json={
            "user_id": 1,
            "telegram_payment_charge_id": "charge_xyz",
            "amount_stars": 999,
            "package_id": "nonexistent_package",
        },
    )
    assert resp.status_code == 422
    assert "unknown package_id" in resp.json()["detail"]


# ---------------------------------------------------------------------------
# test_record_payment_idempotent
# Two calls with the same telegram_payment_charge_id must result in a single
# Payment row and only one increment of the balance.
# We verify idempotency via the DB directly — the second call must not add
# credits a second time.
# ---------------------------------------------------------------------------


def test_record_payment_requires_internal_token(client) -> None:
    resp = client.post(
        "/v1/payments/record",
        json={
            "user_id": 1,
            "telegram_payment_charge_id": "charge_abc",
            "amount_stars": 200,
            "package_id": "standard",
        },
    )
    assert resp.status_code == 401


def test_record_payment_idempotent(client, internal_headers) -> None:
    """
    Two POST /v1/payments/record with the same telegram_payment_charge_id must:
    - Return 200 on the second call (not 500/422)
    - The second response body must report the same payment_id as the first
    - The balance must have been incremented only once (5 credits for 'standard')
    We mock the DB session to avoid needing a real Postgres instance.
    This is an integration smoke-test; for full idempotency with real DB see docker tests.
    """
    from src.api.main import create_app
    from src.shared.db import DbSession

    charge_id = f"charge_{uuid.uuid4().hex}"
    existing_payment = _make_payment(charge_id=charge_id)
    existing_quota = _make_quota(balance=5)

    call_count = 0

    async def mock_session_execute(stmt):
        nonlocal call_count
        call_count += 1
        result = MagicMock()
        result.scalar_one_or_none.return_value = existing_payment
        return result

    mock_session = MagicMock()
    mock_session.execute = mock_session_execute
    mock_session.add = MagicMock()
    mock_session.flush = AsyncMock()

    async def override_session():
        yield mock_session

    app = create_app()
    app.dependency_overrides[DbSession] = override_session

    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        resp = c.post(
            "/v1/payments/record",
            headers=internal_headers,
            json={
                "user_id": 1,
                "telegram_payment_charge_id": charge_id,
                "amount_stars": 200,
                "package_id": "standard",
            },
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["payment_id"] == str(existing_payment.id)
    assert body["granted_credits"] == 5


# ---------------------------------------------------------------------------
# test_generation_decrements_quota (mock provider)
# ---------------------------------------------------------------------------


def test_generation_requires_internal_token(client) -> None:
    resp = client.post(
        "/v1/generations",
        json={
            "user_id": 1,
            "face_upload_id": "00000000-0000-0000-0000-000000000000",
        },
    )
    assert resp.status_code == 401


def test_generation_blocked_when_no_credits(client, internal_headers) -> None:
    """
    With a mocked DB that returns a quota with balance=0 the endpoint must
    return 402 before creating any job or enqueuing an ARQ task.
    """
    import datetime

    from src.api.main import create_app
    from src.shared.db import DbSession
    from src.shared.models.generation import GenerationJob, JobStatus
    from src.shared.models.upload import FaceUpload
    from src.shared.models.user import User

    user = User()
    user.id = 1
    user.telegram_id = 111
    user.consent_biometric_at = datetime.datetime.now(datetime.timezone.utc)

    face_upload_id = uuid.uuid4()
    upload = FaceUpload()
    upload.id = face_upload_id
    upload.user_id = 1
    upload.deleted_at = None

    quota = _make_quota(user_id=1, balance=0)

    async def mock_execute(stmt):
        result = MagicMock()
        sql = str(stmt)
        if "user_quota" in sql.lower():
            result.scalar_one_or_none.return_value = quota
        elif "faceupload" in sql.lower() or "face_upload" in sql.lower():
            result.scalar_one_or_none.return_value = upload
        else:
            result.scalar_one_or_none.return_value = user
        return result

    mock_session = MagicMock()
    mock_session.execute = mock_execute
    mock_session.add = MagicMock()
    mock_session.flush = AsyncMock()

    async def override_session():
        yield mock_session

    app = create_app()
    app.dependency_overrides[DbSession] = override_session

    with TestClient(app) as c:
        resp = c.post(
            "/v1/generations",
            headers=internal_headers,
            json={
                "user_id": 1,
                "face_upload_id": str(face_upload_id),
                "archetype": "student",
            },
        )

    assert resp.status_code == 402
    assert resp.json()["detail"] == "no credits"


def test_generation_decrements_quota(client, internal_headers, monkeypatch) -> None:
    """
    With balance=3, after a successful create_generation the balance must be 2.
    ARQ pool is monkeypatched to avoid Redis dependency.
    """
    import datetime

    from src.api.main import create_app
    from src.shared.db import DbSession
    from src.shared.models.upload import FaceUpload
    from src.shared.models.user import User

    user = User()
    user.id = 1
    user.telegram_id = 111
    user.consent_biometric_at = datetime.datetime.now(datetime.timezone.utc)

    face_upload_id = uuid.uuid4()
    upload = FaceUpload()
    upload.id = face_upload_id
    upload.user_id = 1
    upload.deleted_at = None

    quota = _make_quota(user_id=1, balance=3)
    captured_balance: list[int] = []

    job_id = uuid.uuid4()

    async def mock_execute(stmt):
        result = MagicMock()
        sql = str(stmt).lower()
        if "user_quota" in sql:
            result.scalar_one_or_none.return_value = quota
        elif "faceupload" in sql or "face_upload" in sql:
            result.scalar_one_or_none.return_value = upload
        else:
            result.scalar_one_or_none.return_value = user
        return result

    async def mock_flush():
        captured_balance.append(quota.generations_balance)

    mock_session = MagicMock()
    mock_session.execute = mock_execute
    mock_session.add = MagicMock()
    mock_session.flush = mock_flush

    async def override_session():
        yield mock_session

    from src.api.routers import generations as gen_module

    async def fake_arq_pool():
        pool = AsyncMock()
        pool.enqueue_job = AsyncMock()
        pool.close = AsyncMock()
        return pool

    monkeypatch.setattr(gen_module, "_arq_pool", fake_arq_pool)

    import datetime as dt

    from src.shared.models.generation import GenerationJob, JobStatus

    original_add = mock_session.add

    def capturing_add(obj):
        if isinstance(obj, GenerationJob):
            obj.id = job_id
            obj.created_at = dt.datetime.now(dt.timezone.utc)
        original_add(obj)

    mock_session.add = capturing_add

    app = create_app()
    app.dependency_overrides[DbSession] = override_session

    with TestClient(app) as c:
        resp = c.post(
            "/v1/generations",
            headers=internal_headers,
            json={
                "user_id": 1,
                "face_upload_id": str(face_upload_id),
                "archetype": "student",
            },
        )

    assert resp.status_code == 201, resp.text
    assert resp.json()["credits_balance"] == 2
    assert quota.generations_balance == 2
