from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select

from src.api.deps import require_internal_token
from src.api.schemas import UserOut, UserQuotaOut, UserUpsertIn
from src.shared.config import get_settings
from src.shared.db import DbSession
from src.shared.models.user import User, UserQuota

router = APIRouter(prefix="/v1/users", tags=["users"], dependencies=[Depends(require_internal_token)])


@router.post("/upsert", response_model=UserOut)
async def upsert_user(payload: UserUpsertIn, session: DbSession) -> User:
    result = await session.execute(select(User).where(User.telegram_id == payload.telegram_id))
    user = result.scalar_one_or_none()

    if user is None:
        user = User(
            telegram_id=payload.telegram_id,
            username=payload.username,
            first_name=payload.first_name,
            language_code=payload.language_code,
            consent_biometric_at=datetime.now(timezone.utc) if payload.consent_biometric else None,
        )
        session.add(user)
        await session.flush()
        session.add(
            UserQuota(
                user_id=user.id,
                generations_balance=get_settings().free_trial_credits,
            )
        )
    else:
        user.username = payload.username or user.username
        user.first_name = payload.first_name or user.first_name
        user.language_code = payload.language_code or user.language_code
        if payload.consent_biometric and user.consent_biometric_at is None:
            user.consent_biometric_at = datetime.now(timezone.utc)

    await session.flush()
    return user


@router.get("/me/quota", response_model=UserQuotaOut)
async def get_user_quota(
    telegram_id: Annotated[int, Query()],
    session: DbSession,
) -> UserQuotaOut:
    """
    Returns the quota for the user identified by telegram_id.
    Used by the bot for /balance command.
    """
    user = (
        await session.execute(select(User).where(User.telegram_id == telegram_id))
    ).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")

    quota = (
        await session.execute(select(UserQuota).where(UserQuota.user_id == user.id))
    ).scalar_one_or_none()
    if quota is None:
        raise HTTPException(status_code=404, detail="quota not found")

    return UserQuotaOut.model_validate(quota)
