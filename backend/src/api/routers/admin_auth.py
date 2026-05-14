from datetime import datetime, timezone

import structlog
from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import select

from src.api.schemas import AdminLoginIn, AdminTokenOut
from src.api.security import create_access_token, verify_password
from src.shared.config import get_settings
from src.shared.db import DbSession
from src.shared.models.admin import AdminUser
from src.shared.redis_client import get_redis

log = structlog.get_logger(__name__)

router = APIRouter(prefix="/admin/auth", tags=["admin-auth"])

_RATE_LIMIT_WINDOW_SECONDS = 60
_RATE_LIMIT_MAX_ATTEMPTS = 5


async def _check_rate_limit(client_ip: str, email: str) -> None:
    """
    Block brute-force on admin login. Keyed on IP+email so an attacker can't lock
    out a known admin account by exhausting attempts on it.
    """
    redis = get_redis()
    key = f"admin:login:{client_ip}:{email}"
    count = await redis.incr(key)
    if count == 1:
        await redis.expire(key, _RATE_LIMIT_WINDOW_SECONDS)
    if count > _RATE_LIMIT_MAX_ATTEMPTS:
        log.warning("admin_login_rate_limited", ip=client_ip, email_hash=hash(email))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="too many attempts; try again in a minute",
        )


@router.post("/login", response_model=AdminTokenOut)
async def admin_login(
    payload: AdminLoginIn, request: Request, session: DbSession
) -> AdminTokenOut:
    client_ip = request.client.host if request.client else "unknown"
    await _check_rate_limit(client_ip, payload.email)

    result = await session.execute(select(AdminUser).where(AdminUser.email == payload.email))
    admin = result.scalar_one_or_none()
    if admin is None or not verify_password(payload.password, admin.password_hash):
        log.info("admin_login_failed", ip=client_ip, email_hash=hash(payload.email))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid credentials"
        )

    admin.last_login_at = datetime.now(timezone.utc)
    await session.flush()
    log.info("admin_login_succeeded", ip=client_ip, admin_id=admin.id)

    settings = get_settings()
    token = create_access_token(subject=admin.email)
    return AdminTokenOut(
        access_token=token,
        expires_in=settings.admin_jwt_expire_minutes * 60,
    )
