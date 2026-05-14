from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from src.api.deps import require_admin
from src.api.schemas import AdminStatsOut
from src.shared.db import DbSession
from src.shared.models.generation import GenerationJob, JobStatus
from src.shared.models.payment import Payment
from src.shared.models.user import User

router = APIRouter(prefix="/admin/stats", tags=["admin-stats"])


@router.get("", response_model=AdminStatsOut)
async def get_stats(session: DbSession, _admin=Depends(require_admin)) -> AdminStatsOut:
    now = datetime.now(timezone.utc)
    day_ago = now - timedelta(hours=24)

    total_users = (await session.execute(select(func.count(User.id)))).scalar_one()
    new_users_24h = (
        await session.execute(select(func.count(User.id)).where(User.created_at >= day_ago))
    ).scalar_one()

    generations_total = (await session.execute(select(func.count(GenerationJob.id)))).scalar_one()
    generations_24h = (
        await session.execute(
            select(func.count(GenerationJob.id)).where(GenerationJob.created_at >= day_ago)
        )
    ).scalar_one()
    generations_succeeded_24h = (
        await session.execute(
            select(func.count(GenerationJob.id)).where(
                GenerationJob.created_at >= day_ago, GenerationJob.status == JobStatus.succeeded
            )
        )
    ).scalar_one()
    generations_failed_24h = (
        await session.execute(
            select(func.count(GenerationJob.id)).where(
                GenerationJob.created_at >= day_ago,
                GenerationJob.status.in_([JobStatus.failed, JobStatus.nsfw_rejected]),
            )
        )
    ).scalar_one()

    revenue_stars_24h = (
        await session.execute(
            select(func.coalesce(func.sum(Payment.amount_stars), 0)).where(
                Payment.created_at >= day_ago,
                Payment.status == "confirmed",
            )
        )
    ).scalar_one()

    cost_usd_24h = (
        await session.execute(
            select(func.coalesce(func.sum(GenerationJob.cost_usd), 0)).where(
                GenerationJob.created_at >= day_ago
            )
        )
    ).scalar_one()

    return AdminStatsOut(
        total_users=total_users,
        new_users_24h=new_users_24h,
        generations_total=generations_total,
        generations_24h=generations_24h,
        generations_succeeded_24h=generations_succeeded_24h,
        generations_failed_24h=generations_failed_24h,
        revenue_stars_24h=int(revenue_stars_24h),
        cost_usd_24h=float(cost_usd_24h),
    )
