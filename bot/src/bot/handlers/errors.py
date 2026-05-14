from __future__ import annotations

from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import ErrorEvent
import structlog

from ..i18n import t

router = Router(name="errors")
log = structlog.get_logger(__name__)


@router.errors()
async def global_error_handler(event: ErrorEvent, state: FSMContext | None = None) -> bool:
    exc = event.exception
    update = event.update

    telegram_id: int | None = None
    if update.message:
        telegram_id = update.message.from_user.id if update.message.from_user else None
    elif update.callback_query:
        telegram_id = update.callback_query.from_user.id

    log.error(
        "unhandled_exception",
        telegram_id=telegram_id,
        exc_type=type(exc).__name__,
        exc=str(exc),
    )

    # Clear FSM so the user is never stuck
    if state is not None:
        await state.clear()

    # Notify the user with a safe, non-technical message
    try:
        if update.message:
            await update.message.answer(t("unexpected_error"))
        elif update.callback_query and update.callback_query.message:
            await update.callback_query.message.answer(t("unexpected_error"))
            await update.callback_query.answer()
    except Exception:
        pass  # Do not recurse on send failure

    return True  # Mark the error as handled — stops propagation
