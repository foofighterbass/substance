from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func, select
from sqlalchemy.orm import joinedload

from src.api.deps import require_admin
from src.api.schemas import AdminUserListItem
from src.shared.db import DbSession
from src.shared.models.user import User, UserQuota

router = APIRouter(prefix="/admin/users", tags=["admin-users"])


@router.get("", response_model=list[AdminUserListItem])
async def list_users(
    session: DbSession,
    _admin=Depends(require_admin),
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    q: str | None = None,
) -> list[AdminUserListItem]:
    stmt = (
        select(User, UserQuota.generations_balance)
        .join(UserQuota, UserQuota.user_id == User.id, isouter=True)
        .order_by(desc(User.created_at))
        .limit(limit)
        .offset(offset)
    )
    if q:
        like = f"%{q}%"
        stmt = stmt.where((User.username.ilike(like)) | (User.first_name.ilike(like)))

    rows = (await session.execute(stmt)).all()
    return [
        AdminUserListItem(
            id=row.User.id,
            telegram_id=row.User.telegram_id,
            username=row.User.username,
            first_name=row.User.first_name,
            created_at=row.User.created_at,
            consent_biometric_at=row.User.consent_biometric_at,
            generations_balance=row.generations_balance or 0,
        )
        for row in rows
    ]


@router.get("/{user_id}", response_model=AdminUserListItem)
async def get_user(user_id: int, session: DbSession, _admin=Depends(require_admin)) -> AdminUserListItem:
    stmt = (
        select(User, UserQuota.generations_balance)
        .join(UserQuota, UserQuota.user_id == User.id, isouter=True)
        .where(User.id == user_id)
    )
    row = (await session.execute(stmt)).first()
    if row is None:
        raise HTTPException(status_code=404, detail="user not found")
    return AdminUserListItem(
        id=row.User.id,
        telegram_id=row.User.telegram_id,
        username=row.User.username,
        first_name=row.User.first_name,
        created_at=row.User.created_at,
        consent_biometric_at=row.User.consent_biometric_at,
        generations_balance=row.generations_balance or 0,
    )
