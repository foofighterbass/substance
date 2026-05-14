from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject, Update


class StructlogMiddleware(BaseMiddleware):
    """
    Binds telegram_id to the structlog context for every update.
    Never logs username, first_name, or message text.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        telegram_id: int | None = None
        update_type: str = "unknown"

        if isinstance(event, Update):
            if event.message and event.message.from_user:
                telegram_id = event.message.from_user.id
                update_type = "message"
            elif event.callback_query and event.callback_query.from_user:
                telegram_id = event.callback_query.from_user.id
                update_type = "callback_query"
        elif isinstance(event, Message) and event.from_user:
            telegram_id = event.from_user.id
            update_type = "message"
        elif isinstance(event, CallbackQuery) and event.from_user:
            telegram_id = event.from_user.id
            update_type = "callback_query"

        with structlog.contextvars.bound_contextvars(
            telegram_id=telegram_id,
            update_type=update_type,
        ):
            return await handler(event, data)
