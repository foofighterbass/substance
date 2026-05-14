import uuid
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from src.api.deps import require_admin, require_internal_token
from src.api.schemas import AdminPaymentItem, PaymentRecordIn, PaymentRecordOut
from src.shared.db import DbSession
from src.shared.models.admin import AdminUser
from src.shared.models.payment import Payment
from src.shared.models.user import UserQuota
from src.shared.packages import PACKAGES

log = structlog.get_logger(__name__)

router = APIRouter(tags=["payments"])


@router.post(
    "/v1/payments/record",
    response_model=PaymentRecordOut,
    dependencies=[Depends(require_internal_token)],
)
async def record_payment(payload: PaymentRecordIn, session: DbSession) -> PaymentRecordOut:
    """
    Called by the bot after successful_payment event.
    Idempotent: if telegram_payment_charge_id already exists, returns existing record
    without granting credits again.
    """
    if payload.package_id not in PACKAGES:
        raise HTTPException(status_code=422, detail=f"unknown package_id: {payload.package_id!r}")

    expected_stars = PACKAGES[payload.package_id]["stars"]
    if payload.amount_stars != expected_stars:
        log.warning(
            "payment_amount_mismatch",
            telegram_payment_charge_id=payload.telegram_payment_charge_id,
            package_id=payload.package_id,
            expected_stars=expected_stars,
            received_stars=payload.amount_stars,
        )
        raise HTTPException(
            status_code=422,
            detail=f"amount_stars mismatch: expected {expected_stars}, got {payload.amount_stars}",
        )

    granted_credits = PACKAGES[payload.package_id]["credits"]

    existing = (
        await session.execute(
            select(Payment).where(
                Payment.telegram_payment_charge_id == payload.telegram_payment_charge_id
            )
        )
    ).scalar_one_or_none()

    if existing is not None:
        quota = (
            await session.execute(
                select(UserQuota).where(UserQuota.user_id == payload.user_id)
            )
        ).scalar_one_or_none()
        current_balance = quota.generations_balance if quota is not None else 0
        log.info(
            "payment_record_idempotent_hit",
            telegram_payment_charge_id=payload.telegram_payment_charge_id,
            payment_id=str(existing.id),
        )
        return PaymentRecordOut(
            payment_id=existing.id,
            granted_credits=granted_credits,
            new_balance=current_balance,
        )

    payment = Payment(
        id=uuid.uuid4(),
        user_id=payload.user_id,
        provider="stars",
        telegram_payment_charge_id=payload.telegram_payment_charge_id,
        amount_stars=payload.amount_stars,
        package_id=payload.package_id,
        status="confirmed",
    )
    session.add(payment)

    quota = (
        await session.execute(
            select(UserQuota)
            .where(UserQuota.user_id == payload.user_id)
            .with_for_update()
        )
    ).scalar_one_or_none()

    if quota is None:
        raise HTTPException(status_code=404, detail="user_quota not found")

    quota.generations_balance += granted_credits

    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        existing = (
            await session.execute(
                select(Payment).where(
                    Payment.telegram_payment_charge_id == payload.telegram_payment_charge_id
                )
            )
        ).scalar_one()
        quota_after = (
            await session.execute(
                select(UserQuota).where(UserQuota.user_id == payload.user_id)
            )
        ).scalar_one_or_none()
        current_balance = quota_after.generations_balance if quota_after is not None else 0
        log.info(
            "payment_record_race_idempotent",
            telegram_payment_charge_id=payload.telegram_payment_charge_id,
        )
        return PaymentRecordOut(
            payment_id=existing.id,
            granted_credits=granted_credits,
            new_balance=current_balance,
        )

    log.info(
        "payment_recorded",
        payment_id=str(payment.id),
        telegram_payment_charge_id=payload.telegram_payment_charge_id,
        amount_stars=payload.amount_stars,
        package_id=payload.package_id,
        granted_credits=granted_credits,
        new_balance=quota.generations_balance,
    )
    return PaymentRecordOut(
        payment_id=payment.id,
        granted_credits=granted_credits,
        new_balance=quota.generations_balance,
    )


@router.post(
    "/v1/payments/refund/{payment_id}",
    response_model=AdminPaymentItem,
)
async def refund_payment(
    payment_id: uuid.UUID,
    session: DbSession,
    _admin: AdminUser = Depends(require_admin),
) -> AdminPaymentItem:
    """
    Admin-only. Marks payment as refunded and decrements user balance (floor at 0).
    The bot must separately call Telegram refundStarPayment using the
    telegram_payment_charge_id returned in this response.
    """
    payment = (
        await session.execute(select(Payment).where(Payment.id == payment_id))
    ).scalar_one_or_none()
    if payment is None:
        raise HTTPException(status_code=404, detail="payment not found")
    if payment.status == "refunded":
        raise HTTPException(status_code=409, detail="payment already refunded")
    if payment.status != "confirmed":
        raise HTTPException(status_code=409, detail="only confirmed payments can be refunded")

    payment.status = "refunded"

    if payment.package_id and payment.package_id in PACKAGES:
        credits_to_revoke = PACKAGES[payment.package_id]["credits"]
        quota = (
            await session.execute(
                select(UserQuota)
                .where(UserQuota.user_id == payment.user_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if quota is not None:
            quota.generations_balance = max(0, quota.generations_balance - credits_to_revoke)

    await session.flush()
    log.info(
        "payment_refunded",
        payment_id=str(payment.id),
        telegram_payment_charge_id=payment.telegram_payment_charge_id,
        user_id=payment.user_id,
    )
    return AdminPaymentItem.model_validate(payment)


@router.get(
    "/admin/payments",
    response_model=list[AdminPaymentItem],
)
async def list_payments(
    session: DbSession,
    _admin: AdminUser = Depends(require_admin),
    status: Annotated[str | None, Query()] = None,
    user_id: Annotated[int | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[AdminPaymentItem]:
    stmt = select(Payment).order_by(Payment.created_at.desc()).limit(limit).offset(offset)
    if status is not None:
        stmt = stmt.where(Payment.status == status)
    if user_id is not None:
        stmt = stmt.where(Payment.user_id == user_id)
    rows = (await session.execute(stmt)).scalars().all()
    return [AdminPaymentItem.model_validate(r) for r in rows]
