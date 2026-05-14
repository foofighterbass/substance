"""
Integration tests for user upsert and quota endpoints.
Requires real Postgres — run with: pytest -m integration
"""

from __future__ import annotations

import pytest


pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# upsert_user: create then update
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_upsert_user_create_new(async_client, internal_headers) -> None:
    """POST /v1/users/upsert with a fresh telegram_id creates a user and returns id."""
    resp = await async_client.post(
        "/v1/users/upsert",
        headers=internal_headers,
        json={
            "telegram_id": 100001,
            "username": "alice",
            "first_name": "Alice",
            "consent_biometric": True,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["telegram_id"] == 100001
    assert body["id"] > 0
    assert body["consent_biometric_at"] is not None


@pytest.mark.asyncio
async def test_upsert_user_second_call_returns_same_id(async_client, internal_headers) -> None:
    """Second upsert with same telegram_id returns the same user id."""
    payload = {"telegram_id": 100002, "username": "bob", "consent_biometric": True}

    r1 = await async_client.post("/v1/users/upsert", headers=internal_headers, json=payload)
    assert r1.status_code == 200
    first_id = r1.json()["id"]

    r2 = await async_client.post("/v1/users/upsert", headers=internal_headers, json=payload)
    assert r2.status_code == 200
    assert r2.json()["id"] == first_id


@pytest.mark.asyncio
async def test_upsert_user_update_does_not_clear_consent(async_client, internal_headers) -> None:
    """
    Upsert with consent_biometric=True sets consent_biometric_at.
    A subsequent upsert with consent_biometric=False must NOT clear it.
    """
    tg_id = 100003

    r1 = await async_client.post(
        "/v1/users/upsert",
        headers=internal_headers,
        json={"telegram_id": tg_id, "consent_biometric": True},
    )
    assert r1.status_code == 200
    consent_ts = r1.json()["consent_biometric_at"]
    assert consent_ts is not None

    r2 = await async_client.post(
        "/v1/users/upsert",
        headers=internal_headers,
        json={"telegram_id": tg_id, "consent_biometric": False},
    )
    assert r2.status_code == 200
    assert r2.json()["consent_biometric_at"] == consent_ts


# ---------------------------------------------------------------------------
# get_user_quota
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_quota_created_with_zero_balance(async_client, internal_headers) -> None:
    """Newly upserted user always starts with balance = 0."""
    tg_id = 100004
    await async_client.post(
        "/v1/users/upsert",
        headers=internal_headers,
        json={"telegram_id": tg_id, "consent_biometric": True},
    )

    resp = await async_client.get(
        "/v1/users/me/quota",
        headers=internal_headers,
        params={"telegram_id": tg_id},
    )
    assert resp.status_code == 200
    assert resp.json()["generations_balance"] == 0


@pytest.mark.asyncio
async def test_get_quota_unknown_user_returns_404(async_client, internal_headers) -> None:
    resp = await async_client.get(
        "/v1/users/me/quota",
        headers=internal_headers,
        params={"telegram_id": 999999999},
    )
    assert resp.status_code == 404
