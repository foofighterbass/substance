from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.filters import StateFilter
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
import structlog

from ..i18n import t
from ..states import UserFlow

router = Router(name="archetype")
log = structlog.get_logger(__name__)

ARCHETYPES = ["student", "corporate", "sport", "creative", "selfmade"]

_ARCHETYPE_LABELS: dict[str, str] = {
    "student": "archetype_student",
    "corporate": "archetype_corporate",
    "sport": "archetype_sport",
    "creative": "archetype_creative",
    "selfmade": "archetype_selfmade",
}


def _archetype_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text=t(_ARCHETYPE_LABELS[a]), callback_data=f"archetype:{a}")]
        for a in ARCHETYPES
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


async def send_archetype_prompt(message: Message) -> None:
    await message.answer(t("archetype_prompt"), reply_markup=_archetype_keyboard())


@router.callback_query(
    StateFilter(UserFlow.AwaitingArchetype),
    F.data.startswith("archetype:"),
)
async def cb_archetype_chosen(callback: CallbackQuery, state: FSMContext) -> None:
    archetype = callback.data.split(":")[1]  # type: ignore[union-attr]
    if archetype not in ARCHETYPES:
        await callback.answer("Неизвестный архетип", show_alert=True)
        return

    telegram_id = callback.from_user.id
    log.info("archetype_chosen", telegram_id=telegram_id, archetype=archetype)

    await state.update_data(archetype=archetype)
    await state.set_state(UserFlow.AwaitingBioAge)

    await callback.message.edit_reply_markup(reply_markup=None)  # type: ignore[union-attr]
    await callback.message.answer(t("bio_q1_age"))  # type: ignore[union-attr]
    await callback.answer()
