import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.shared.models.base import Base


class Payment(Base):
    """
    Append-only ledger for payments. Never UPDATE rows — only INSERT.
    Idempotency key: telegram_payment_charge_id (UNIQUE).
    """

    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="No cascade delete — payment records must survive user deletion",
    )
    provider: Mapped[str] = mapped_column(
        String(32), nullable=False, default="stars", comment="stars | yookassa"
    )
    telegram_payment_charge_id: Mapped[str | None] = mapped_column(
        String(256), unique=True, nullable=True, comment="Idempotency key from Telegram"
    )
    amount_stars: Mapped[int | None] = mapped_column(Integer, nullable=True)
    package_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", comment="pending | confirmed | refunded"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
