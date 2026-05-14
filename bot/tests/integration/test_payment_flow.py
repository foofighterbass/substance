"""
Bot integration tests for the payment flow.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.types import SuccessfulPayment, User

from tests.integration.conftest import make_message

pytestmark = pytest.mark.integration


def _storage_key(user_id: int = 111, bot_id: int = 42) -> StorageKey:
    return StorageKey(bot_id=bot_id, chat_id=user_id, user_id=user_id)


# ---------------------------------------------------------------------------
# /buy command → keyboard with 3 packages
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_buy_command_shows_keyboard_with_three_packages(storage) -> None:
    from bot.handlers.payments import cmd_buy
    from bot.packages import PACKAGES

    msg = make_message(text="/buy", user_id=111)
    state_key = _storage_key()
    ctx = FSMContext(storage=storage, key=state_key)

    await cmd_buy(msg)

    msg.answer.assert_called_once()
    call_kwargs = msg.answer.call_args
    markup = call_kwargs.kwargs.get("reply_markup") or call_kwargs.args[1] if len(call_kwargs.args) > 1 else None

    if markup is None and len(call_kwargs.args) >= 2:
        markup = call_kwargs.args[1]
    if markup is None:
        markup = msg.answer.call_args[1].get("reply_markup")

    # Verify one button row per package
    assert markup is not None
    assert len(markup.inline_keyboard) == len(PACKAGES)
    for row in markup.inline_keyboard:
        btn = row[0]
        assert btn.callback_data.startswith("buy:")


# ---------------------------------------------------------------------------
# successful_payment WITH user_db_id in state → record_payment called
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_successful_payment_with_state_calls_record_payment(storage) -> None:
    from bot.handlers.payments import successful_payment

    state_key = _storage_key()
    ctx = FSMContext(storage=storage, key=state_key)
    await ctx.update_data(user_db_id=99, telegram_id=111)

    sp = SuccessfulPayment(
        currency="XTR",
        total_amount=200,
        invoice_payload="standard",
        telegram_payment_charge_id="charge_test_001",
        provider_payment_charge_id="",
    )
    msg = make_message(user_id=111)
    msg.successful_payment = sp

    mock_record_result = {
        "payment_id": "some-uuid",
        "granted_credits": 5,
        "new_balance": 5,
    }

    with patch("bot.handlers.payments.backend") as mock_backend:
        mock_backend.record_payment = AsyncMock(return_value=mock_record_result)
        await successful_payment(msg, ctx)

    mock_backend.record_payment.assert_called_once_with(
        user_id=99,
        telegram_payment_charge_id="charge_test_001",
        amount_stars=200,
        package_id="standard",
    )
    msg.answer.assert_called_once()


# ---------------------------------------------------------------------------
# successful_payment WITHOUT user_db_id → fallback upsert → record_payment
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_successful_payment_without_state_does_fallback_upsert(storage) -> None:
    from bot.handlers.payments import successful_payment

    state_key = _storage_key(user_id=222)
    ctx = FSMContext(storage=storage, key=state_key)
    # Intentionally empty state — no user_db_id

    sp = SuccessfulPayment(
        currency="XTR",
        total_amount=50,
        invoice_payload="try",
        telegram_payment_charge_id="charge_fallback_001",
        provider_payment_charge_id="",
    )
    msg = make_message(user_id=222)
    msg.successful_payment = sp

    upsert_result = {"id": 77, "telegram_id": 222}
    record_result = {"payment_id": "uuid-yyy", "granted_credits": 1, "new_balance": 1}

    with patch("bot.handlers.payments.backend") as mock_backend:
        mock_backend.upsert_user = AsyncMock(return_value=upsert_result)
        mock_backend.record_payment = AsyncMock(return_value=record_result)
        await successful_payment(msg, ctx)

    # Fallback upsert must have been called
    mock_backend.upsert_user.assert_called_once()
    upsert_kwargs = mock_backend.upsert_user.call_args.kwargs
    assert upsert_kwargs["telegram_id"] == 222
    assert upsert_kwargs["consent_biometric"] is False

    # record_payment must be called with the upserted user id
    mock_backend.record_payment.assert_called_once_with(
        user_id=77,
        telegram_payment_charge_id="charge_fallback_001",
        amount_stars=50,
        package_id="try",
    )
    msg.answer.assert_called_once()

    # FSM state must be updated with user_db_id
    data = await ctx.get_data()
    assert data["user_db_id"] == 77


# ---------------------------------------------------------------------------
# successful_payment: backend error during fallback upsert → payment_failed message
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_successful_payment_fallback_upsert_failure_sends_error(storage) -> None:
    from bot.backend_client import BackendError
    from bot.handlers.payments import successful_payment

    state_key = _storage_key(user_id=333)
    ctx = FSMContext(storage=storage, key=state_key)

    sp = SuccessfulPayment(
        currency="XTR",
        total_amount=50,
        invoice_payload="try",
        telegram_payment_charge_id="charge_fail_001",
        provider_payment_charge_id="",
    )
    msg = make_message(user_id=333)
    msg.successful_payment = sp

    with patch("bot.handlers.payments.backend") as mock_backend:
        mock_backend.upsert_user = AsyncMock(side_effect=BackendError(500, "internal error"))
        mock_backend.record_payment = AsyncMock()
        await successful_payment(msg, ctx)

    mock_backend.record_payment.assert_not_called()
    msg.answer.assert_called_once()
    # Message should contain failure indication
    call_text = msg.answer.call_args[0][0]
    assert len(call_text) > 0
