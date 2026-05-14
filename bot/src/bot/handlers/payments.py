"""
Telegram Stars payment handlers.

Flow:
  /buy        → inline keyboard with 3 packages
  buy:<id>    → send_invoice (currency XTR, provider_token="")
  pre_checkout_query  → answer ok=True
  successful_payment  → record_payment on backend → notify user
  /balance    → get_quota from backend → show balance
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
)

from ..backend_client import BackendError, backend
from ..i18n import t
from ..packages import PACKAGES

router = Router(name="payments")
log = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _buy_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton(
                text=t(f"buy_package_{pkg_id}"),
                callback_data=f"buy:{pkg_id}",
            )
        ]
        for pkg_id in PACKAGES
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


# ---------------------------------------------------------------------------
# /buy command
# ---------------------------------------------------------------------------


@router.message(Command("buy"))
async def cmd_buy(message: Message) -> None:
    await message.answer(t("buy_menu_intro"), reply_markup=_buy_keyboard())


# ---------------------------------------------------------------------------
# buy:<package_id> callback → send invoice
# ---------------------------------------------------------------------------


@router.callback_query(F.data.startswith("buy:"))
async def cb_buy_package(callback: CallbackQuery, bot: Bot) -> None:
    package_id = callback.data.split(":", 1)[1]
    if package_id not in PACKAGES:
        await callback.answer("Неизвестный пакет.", show_alert=True)
        return

    pkg = PACKAGES[package_id]
    user = callback.from_user
    log.info("buy_invoice_sending", telegram_id=user.id, package_id=package_id, stars=pkg["stars"])

    await bot.send_invoice(
        chat_id=callback.message.chat.id,
        title=pkg["title"],
        description=t(f"buy_package_{package_id}"),
        payload=package_id,
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(label=pkg["title"], amount=pkg["stars"])],
    )
    await callback.answer()


# ---------------------------------------------------------------------------
# Pre-checkout — must answer within 10 seconds
# ---------------------------------------------------------------------------


@router.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery, bot: Bot) -> None:
    log.info(
        "pre_checkout",
        telegram_id=query.from_user.id,
        amount=query.total_amount,
        payload=query.invoice_payload,
    )
    await bot.answer_pre_checkout_query(query.id, ok=True)


# ---------------------------------------------------------------------------
# successful_payment — write to ledger BEFORE notifying user
# ---------------------------------------------------------------------------


@router.message(F.successful_payment)
async def successful_payment(message: Message, state: FSMContext) -> None:
    sp = message.successful_payment
    package_id = sp.invoice_payload
    charge_id = sp.telegram_payment_charge_id
    amount_stars = sp.total_amount

    log.info(
        "successful_payment_received",
        telegram_id=message.from_user.id,
        telegram_payment_charge_id=charge_id,
        amount_stars=amount_stars,
        package_id=package_id,
    )

    data = await state.get_data()
    user_db_id: int | None = data.get("user_db_id")

    if user_db_id is None:
        # User paid without going through /start first (e.g. deep link).
        # Telegram already charged them — we MUST register the payment, so do a
        # fallback upsert. consent_biometric stays False; they will be prompted
        # before any face upload.
        try:
            upserted = await backend.upsert_user(
                telegram_id=message.from_user.id,
                username=message.from_user.username,
                first_name=message.from_user.first_name,
                language_code=message.from_user.language_code,
                consent_biometric=False,
            )
            user_db_id = upserted["id"]
            await state.update_data(
                user_db_id=user_db_id, telegram_id=message.from_user.id
            )
            log.info("successful_payment_fallback_upsert", user_db_id=user_db_id)
        except BackendError as exc:
            log.error(
                "successful_payment_fallback_upsert_failed",
                telegram_id=message.from_user.id,
                status=exc.status,
            )
            await message.answer(t("payment_failed"))
            return

    try:
        result = await backend.record_payment(
            user_id=user_db_id,
            telegram_payment_charge_id=charge_id,
            amount_stars=amount_stars,
            package_id=package_id,
        )
    except BackendError as exc:
        log.error(
            "record_payment_failed",
            telegram_payment_charge_id=charge_id,
            status=exc.status,
        )
        await message.answer(t("payment_failed"))
        return

    await message.answer(
        t(
            "payment_succeeded",
            credits=result["granted_credits"],
            balance=result["new_balance"],
        )
    )


# ---------------------------------------------------------------------------
# /balance command
# ---------------------------------------------------------------------------


@router.message(Command("balance"))
async def cmd_balance(message: Message, state: FSMContext) -> None:
    telegram_id = message.from_user.id
    try:
        quota = await backend.get_quota(telegram_id=telegram_id)
    except BackendError as exc:
        log.error("get_quota_failed", telegram_id=telegram_id, status=exc.status)
        await message.answer(t("backend_error"))
        return

    balance = quota.get("generations_balance", 0)
    if balance == 0:
        await message.answer(t("no_credits"))
    else:
        await message.answer(t("balance_info", balance=balance))
