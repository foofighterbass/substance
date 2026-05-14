from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
import structlog

from ..backend_client import BackendError, backend
from ..i18n import t
from ..states import UserFlow

router = Router(name="start")
log = structlog.get_logger(__name__)

_CONSENT_CB = "consent:accept"


def _consent_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=t("consent_button"), callback_data=_CONSENT_CB)]]
    )


@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    if data.get("consent_given"):
        await state.set_state(UserFlow.AwaitingFace)
        await message.answer(t("consent_already_given"))
        return

    await state.clear()
    await message.answer(t("start_welcome"), reply_markup=_consent_keyboard(), parse_mode="HTML")


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(t("help_text"))


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    current = await state.get_state()
    if current is None:
        await message.answer(t("cancel_nothing"))
        return
    await state.clear()
    await message.answer(t("cancel_ok"))


@router.callback_query(F.data == _CONSENT_CB)
async def cb_consent_accept(callback: CallbackQuery, state: FSMContext) -> None:
    user = callback.from_user
    log.info("consent_accepted", telegram_id=user.id)

    try:
        result = await backend.upsert_user(
            telegram_id=user.id,
            username=user.username,
            first_name=user.first_name,
            language_code=user.language_code,
            consent_biometric=True,
        )
    except BackendError as exc:
        log.error("consent_upsert_error", telegram_id=user.id, status=exc.status)
        await callback.answer(t("backend_error"), show_alert=True)
        return

    await state.update_data(
        consent_given=True,
        telegram_id=user.id,
        user_db_id=result["id"],
    )
    await state.set_state(UserFlow.AwaitingFace)
    await callback.message.edit_reply_markup(reply_markup=None)  # type: ignore[union-attr]
    await callback.message.answer(t("consent_accepted"))  # type: ignore[union-attr]
    await callback.answer()
