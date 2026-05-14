"""
Integration tests for admin authentication and JWT-protected endpoints.
"""

from __future__ import annotations

import pytest

from tests.integration.factories import make_admin_user

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Login: wrong password → 401
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_admin_login_wrong_password_401(async_client, db_session) -> None:
    await make_admin_user(db_session, email="admin_wrong@test.com", password="correct")
    await db_session.commit()

    resp = await async_client.post(
        "/admin/auth/login",
        json={"email": "admin_wrong@test.com", "password": "wrong"},
    )
    assert resp.status_code == 401
    assert "invalid credentials" in resp.json()["detail"]


# ---------------------------------------------------------------------------
# Login: unknown email → 401
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_admin_login_unknown_email_401(async_client, db_session) -> None:
    resp = await async_client.post(
        "/admin/auth/login",
        json={"email": "nobody@test.com", "password": "any"},
    )
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Login: correct credentials → JWT returned
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_admin_login_correct_credentials_returns_token(
    async_client, db_session
) -> None:
    await make_admin_user(db_session, email="admin_ok@test.com", password="mypassword")
    await db_session.commit()

    resp = await async_client.post(
        "/admin/auth/login",
        json={"email": "admin_ok@test.com", "password": "mypassword"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "access_token" in body
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0


# ---------------------------------------------------------------------------
# Authenticated request to /admin/stats succeeds with valid token
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_admin_stats_accessible_with_valid_token(
    async_client, db_session
) -> None:
    await make_admin_user(db_session, email="stats_admin@test.com", password="pass123")
    await db_session.commit()

    login_resp = await async_client.post(
        "/admin/auth/login",
        json={"email": "stats_admin@test.com", "password": "pass123"},
    )
    token = login_resp.json()["access_token"]

    stats_resp = await async_client.get(
        "/admin/stats",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert stats_resp.status_code == 200
    body = stats_resp.json()
    # Verify expected keys exist
    assert "total_users" in body
    assert "generations_total" in body
    assert "revenue_stars_24h" in body


# ---------------------------------------------------------------------------
# /admin/stats with no token → 401
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_admin_stats_no_token_401(async_client) -> None:
    resp = await async_client.get("/admin/stats")
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# /admin/stats with tampered token → 401
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_admin_stats_tampered_token_401(async_client, db_session) -> None:
    await make_admin_user(db_session, email="tamper_admin@test.com", password="pass")
    await db_session.commit()

    login_resp = await async_client.post(
        "/admin/auth/login",
        json={"email": "tamper_admin@test.com", "password": "pass"},
    )
    real_token = login_resp.json()["access_token"]

    # Corrupt the signature portion
    parts = real_token.split(".")
    tampered = parts[0] + "." + parts[1] + ".invalidsignatureXXX"

    resp = await async_client.get(
        "/admin/stats",
        headers={"Authorization": f"Bearer {tampered}"},
    )
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Expired token → 401
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_admin_stats_expired_token_401(async_client, db_session) -> None:
    """Issue a token with exp in the past via direct JWT encoding."""
    import time
    from jose import jwt
    import os

    secret = os.environ.get("ADMIN_JWT_SECRET", "test-jwt-secret-please-rotate")
    expired_payload = {
        "sub": "expired_admin@test.com",
        "iat": int(time.time()) - 7200,
        "exp": int(time.time()) - 3600,
    }
    expired_token = jwt.encode(expired_payload, secret, algorithm="HS256")

    resp = await async_client.get(
        "/admin/stats",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert resp.status_code == 401
