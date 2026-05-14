"""
Integration tests for payment recording and idempotency.
Uses real Postgres — no mocks for the DB layer.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from src.shared.models.payment import Payment
from src.shared.models.user import UserQuota
from tests.integration.factories import make_payment, make_user

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# First record_payment: inserts row, increments balance
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_record_payment_first_call_grants_credits(
    async_client, db_session, internal_headers
) -> None:
    user = await make_user(db_session, telegram_id=400001, balance=0)
    charge_id = f"charge_{uuid.uuid4().hex}"

    resp = await async_client.post(
        "/v1/payments/record",
        headers=internal_headers,
        json={
            "user_id": user.id,
            "telegram_payment_charge_id": charge_id,
            "amount_stars": 200,
            "package_id": "standard",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["granted_credits"] == 5
    assert body["new_balance"] == 5

    quota = (
        await db_session.execute(select(UserQuota).where(UserQuota.user_id == user.id))
    ).scalar_one()
    assert quota.generations_balance == 5


# ---------------------------------------------------------------------------
# Idempotency: second call with same charge_id must NOT add credits again
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_record_payment_idempotent_same_charge_id(
    async_client, db_session, internal_headers
) -> None:
    user = await make_user(db_session, telegram_id=400002, balance=0)
    charge_id = f"charge_{uuid.uuid4().hex}"
    payload = {
        "user_id": user.id,
        "telegram_payment_charge_id": charge_id,
        "amount_stars": 200,
        "package_id": "standard",
    }

    r1 = await async_client.post("/v1/payments/record", headers=internal_headers, json=payload)
    assert r1.status_code == 200
    first_payment_id = r1.json()["payment_id"]

    r2 = await async_client.post("/v1/payments/record", headers=internal_headers, json=payload)
    assert r2.status_code == 200
    assert r2.json()["payment_id"] == first_payment_id

    # Balance must still be 5, not 10
    quota = (
        await db_session.execute(select(UserQuota).where(UserQuota.user_id == user.id))
    ).scalar_one()
    assert quota.generations_balance == 5

    # Exactly one payment row in DB
    payments = (
        await db_session.execute(
            select(Payment).where(Payment.telegram_payment_charge_id == charge_id)
        )
    ).scalars().all()
    assert len(payments) == 1


# ---------------------------------------------------------------------------
# amount_stars mismatch → 422
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_record_payment_amount_mismatch_422(
    async_client, db_session, internal_headers
) -> None:
    user = await make_user(db_session, telegram_id=400003, balance=0)

    resp = await async_client.post(
        "/v1/payments/record",
        headers=internal_headers,
        json={
            "user_id": user.id,
            "telegram_payment_charge_id": f"charge_{uuid.uuid4().hex}",
            "amount_stars": 123,  # wrong — standard expects 200
            "package_id": "standard",
        },
    )
    assert resp.status_code == 422
    assert "mismatch" in resp.json()["detail"].lower()


# ---------------------------------------------------------------------------
# Unknown package_id → 422
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_record_payment_unknown_package_422(
    async_client, db_session, internal_headers
) -> None:
    user = await make_user(db_session, telegram_id=400004, balance=0)

    resp = await async_client.post(
        "/v1/payments/record",
        headers=internal_headers,
        json={
            "user_id": user.id,
            "telegram_payment_charge_id": f"charge_{uuid.uuid4().hex}",
            "amount_stars": 999,
            "package_id": "nonexistent",
        },
    )
    assert resp.status_code == 422
    assert "unknown package_id" in resp.json()["detail"]


# ---------------------------------------------------------------------------
# Refund: payment.status = refunded, balance decremented (floor 0)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_refund_payment_decrements_balance(
    async_client, db_session, internal_headers
) -> None:
    user = await make_user(db_session, telegram_id=400005, balance=5)
    payment = await make_payment(
        db_session, user=user, package_id="standard", amount_stars=200, status="confirmed"
    )

    # Create admin token
    from tests.integration.factories import make_admin_user
    from src.api.security import create_access_token

    admin = await make_admin_user(db_session, email="refund_admin@test.com")
    token = create_access_token(subject=admin.email)
    admin_headers = {"Authorization": f"Bearer {token}"}

    resp = await async_client.post(
        f"/v1/payments/refund/{payment.id}",
        headers=admin_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "refunded"

    # Verify DB balance decremented
    await db_session.refresh(
        (await db_session.execute(select(UserQuota).where(UserQuota.user_id == user.id))).scalar_one()
    )
    quota = (
        await db_session.execute(select(UserQuota).where(UserQuota.user_id == user.id))
    ).scalar_one()
    # standard package grants 5 credits, user had 5 → after refund: max(0, 5-5) = 0
    assert quota.generations_balance == 0


@pytest.mark.asyncio
async def test_refund_payment_floors_at_zero(
    async_client, db_session, internal_headers
) -> None:
    """If balance is already 0 (credits spent), refund must not make it negative."""
    user = await make_user(db_session, telegram_id=400006, balance=0)
    payment = await make_payment(
        db_session, user=user, package_id="standard", amount_stars=200, status="confirmed"
    )

    from tests.integration.factories import make_admin_user
    from src.api.security import create_access_token

    admin = await make_admin_user(db_session, email="refund_admin2@test.com")
    token = create_access_token(subject=admin.email)
    admin_headers = {"Authorization": f"Bearer {token}"}

    resp = await async_client.post(
        f"/v1/payments/refund/{payment.id}",
        headers=admin_headers,
    )
    assert resp.status_code == 200

    quota = (
        await db_session.execute(select(UserQuota).where(UserQuota.user_id == user.id))
    ).scalar_one()
    assert quota.generations_balance == 0


@pytest.mark.asyncio
async def test_double_refund_returns_409(
    async_client, db_session, internal_headers
) -> None:
    """Attempting to refund an already-refunded payment must return 409."""
    user = await make_user(db_session, telegram_id=400007, balance=0)
    payment = await make_payment(
        db_session, user=user, package_id="try", amount_stars=50, status="refunded"
    )

    from tests.integration.factories import make_admin_user
    from src.api.security import create_access_token

    admin = await make_admin_user(db_session, email="refund_admin3@test.com")
    token = create_access_token(subject=admin.email)
    admin_headers = {"Authorization": f"Bearer {token}"}

    resp = await async_client.post(
        f"/v1/payments/refund/{payment.id}",
        headers=admin_headers,
    )
    assert resp.status_code == 409
    assert "already refunded" in resp.json()["detail"]
