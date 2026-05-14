from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.filters import StateFilter
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
import structlog

from ..i18n import t
from ..states import UserFlow
from .generation import trigger_generation

router = Router(name="bio_inputs")
log = structlog.get_logger(__name__)


def _tone_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=t("bio_tone_serious"), callback_data="bio_tone:serious"),
                InlineKeyboardButton(text=t("bio_tone_ironic"), callback_data="bio_tone:ironic"),
            ]
        ]
    )


@router.message(StateFilter(UserFlow.AwaitingBioAge))
async def bio_age(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    if not text.isdigit() or not (18 <= int(text) <= 99):
        await message.answer(t("bio_invalid_age"))
        return

    await state.update_data(bio_age=int(text))
    await state.set_state(UserFlow.AwaitingBioProfession)
    await message.answer(t("bio_q2_profession"))


@router.message(StateFilter(UserFlow.AwaitingBioProfession))
async def bio_profession(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    await state.update_data(bio_profession=text[:64])
    await state.set_state(UserFlow.AwaitingBioFacts)
    await message.answer(t("bio_q3_facts"))


@router.message(StateFilter(UserFlow.AwaitingBioFacts))
async def bio_facts(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    await state.update_data(bio_facts=text[:256])
    await state.set_state(UserFlow.AwaitingBioTone)
    await message.answer(t("bio_q4_tone"), reply_markup=_tone_keyboard())


@router.callback_query(
    StateFilter(UserFlow.AwaitingBioTone),
    F.data.startswith("bio_tone:"),
)
async def cb_bio_tone(callback: CallbackQuery, state: FSMContext) -> None:
    tone = callback.data.split(":")[1]  # type: ignore[union-attr]
    await state.update_data(bio_tone=tone)

    telegram_id = callback.from_user.id
    log.info("bio_inputs_complete", telegram_id=telegram_id)

    await callback.message.edit_reply_markup(reply_markup=None)  # type: ignore[union-attr]
    await callback.answer()

    await trigger_generation(callback.message, state)  # type: ignore[arg-type]
