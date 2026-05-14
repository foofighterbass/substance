from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select

from src.api.deps import require_admin
from src.api.schemas import AdminGenerationItem
from src.shared.db import DbSession
from src.shared.models.generation import GenerationJob

router = APIRouter(prefix="/admin/generations", tags=["admin-generations"])


@router.get("", response_model=list[AdminGenerationItem])
async def list_generations(
    session: DbSession,
    _admin=Depends(require_admin),
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    status_filter: str | None = Query(default=None, alias="status"),
) -> list[AdminGenerationItem]:
    stmt = select(GenerationJob).order_by(desc(GenerationJob.created_at)).limit(limit).offset(offset)
    if status_filter:
        stmt = stmt.where(GenerationJob.status == status_filter)
    rows = (await session.execute(stmt)).scalars().all()
    return [
        AdminGenerationItem(
            id=r.id,
            user_id=r.user_id,
            status=r.status.value if hasattr(r.status, "value") else str(r.status),
            provider=r.provider,
            cost_usd=float(r.cost_usd) if r.cost_usd is not None else None,
            created_at=r.created_at,
            finished_at=r.finished_at,
        )
        for r in rows
    ]
