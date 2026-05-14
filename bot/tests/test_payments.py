"""
Bot payment handler tests.
Uses aiogram's test utilities and mocked BackendClient.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from bot.packages import PACKAGES


# ---------------------------------------------------------------------------
# test_buy_menu_inline_keyboard
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_buy_menu_inline_keyboard() -> None:
    """
    /buy command must send a message containing one inline button per package,
    with callback_data matching buy:<package_id>.
    """
    from aiogram.types import InlineKeyboardMarkup

    from bot.handlers.payments import _buy_keyboard

    keyboard: InlineKeyboardMarkup = _buy_keyboard()
    rows = keyboard.inline_keyboard

    assert len(rows) == len(PACKAGES), "One row per package expected"
    package_ids = list(PACKAGES.keys())
    for i, package_id in enumerate(package_ids):
        btn = rows[i][0]
        assert btn.callback_data == f"buy:{package_id}"


# ---------------------------------------------------------------------------
# test_record_payment_called_on_successful_payment
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_record_payment_called_on_successful_payment() -> None:
    """
    When the bot receives a successful_payment update it must call
    backend.record_payment with the correct arguments.
    """
    from aiogram.types import (
        Chat,
        Message,
        SuccessfulPayment,
        Update,
        User,
    )

    charge_id = "test_charge_123"
    package_id = "standard"
    amount_stars = 200
    user_db_id = 42

    mock_payment = SuccessfulPayment(
        currency="XTR",
        total_amount=amount_stars,
        invoice_payload=package_id,
        telegram_payment_charge_id=charge_id,
        provider_payment_charge_id="",
    )

    mock_record_result = {
        "payment_id": "uuid-xxx",
        "granted_credits": 5,
        "new_balance": 5,
    }

    with patch("bot.handlers.payments.backend") as mock_backend:
        mock_backend.record_payment = AsyncMock(return_value=mock_record_result)

        from bot.handlers.payments import successful_payment

        mock_message = MagicMock(spec=Message)
        mock_message.successful_payment = mock_payment
        mock_from_user = MagicMock(spec=User)
        mock_from_user.id = 111
        mock_message.from_user = mock_from_user
        mock_message.answer = AsyncMock()

        mock_state = MagicMock()
        mock_state.get_data = AsyncMock(return_value={"user_db_id": user_db_id})

        await successful_payment(mock_message, mock_state)

        mock_backend.record_payment.assert_called_once_with(
            user_id=user_db_id,
            telegram_payment_charge_id=charge_id,
            amount_stars=amount_stars,
            package_id=package_id,
        )

        mock_message.answer.assert_called_once()
        call_args = mock_message.answer.call_args[0][0]
        assert "5" in call_args
        assert "5" in call_args


@pytest.mark.asyncio
async def test_record_payment_no_user_db_id_does_fallback_upsert() -> None:
    """
    Telegram already charged the user; if user_db_id is missing from FSM state
    (e.g. deep-link to invoice), the handler must do a fallback upsert_user and
    still record the payment so the user is not double-billed without credit.
    """
    from aiogram.types import Message, SuccessfulPayment, User

    mock_payment = SuccessfulPayment(
        currency="XTR",
        total_amount=50,
        invoice_payload="try",
        telegram_payment_charge_id="charge_abc",
        provider_payment_charge_id="",
    )

    with patch("bot.handlers.payments.backend") as mock_backend:
        mock_backend.upsert_user = AsyncMock(return_value={"id": 77})
        mock_backend.record_payment = AsyncMock(
            return_value={"payment_id": "p1", "granted_credits": 1, "new_balance": 1}
        )

        from bot.handlers.payments import successful_payment

        mock_message = MagicMock(spec=Message)
        mock_message.successful_payment = mock_payment
        mock_from_user = MagicMock(spec=User)
        mock_from_user.id = 999
        mock_from_user.username = "u"
        mock_from_user.first_name = "F"
        mock_from_user.language_code = "ru"
        mock_message.from_user = mock_from_user
        mock_message.answer = AsyncMock()

        mock_state = MagicMock()
        mock_state.get_data = AsyncMock(return_value={})
        mock_state.update_data = AsyncMock()

        await successful_payment(mock_message, mock_state)

        mock_backend.upsert_user.assert_awaited_once()
        mock_backend.record_payment.assert_awaited_once()
        mock_backend.record_payment.assert_called_with(
            user_id=77,
            telegram_payment_charge_id="charge_abc",
            amount_stars=50,
            package_id="try",
        )
        mock_message.answer.assert_called_once()


@pytest.mark.asyncio
async def test_buy_callback_sends_invoice() -> None:
    """
    buy:<package_id> callback must call bot.send_invoice with currency=XTR
    and provider_token="" (Stars mode).
    """
    from aiogram.types import CallbackQuery, Chat, Message, User

    with patch("bot.handlers.payments.backend"):
        from bot.handlers.payments import cb_buy_package

        mock_callback = MagicMock(spec=CallbackQuery)
        mock_callback.data = "buy:standard"
        mock_from_user = MagicMock(spec=User)
        mock_from_user.id = 111
        mock_callback.from_user = mock_from_user

        mock_msg = MagicMock(spec=Message)
        mock_chat = MagicMock(spec=Chat)
        mock_chat.id = 111
        mock_msg.chat = mock_chat
        mock_callback.message = mock_msg
        mock_callback.answer = AsyncMock()

        mock_bot = MagicMock()
        mock_bot.send_invoice = AsyncMock()

        await cb_buy_package(mock_callback, mock_bot)

        mock_bot.send_invoice.assert_called_once()
        call_kwargs = mock_bot.send_invoice.call_args.kwargs
        assert call_kwargs["currency"] == "XTR"
        assert call_kwargs["provider_token"] == ""
        assert call_kwargs["payload"] == "standard"
        assert call_kwargs["prices"][0].amount == PACKAGES["standard"]["stars"]
