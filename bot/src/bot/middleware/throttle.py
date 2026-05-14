from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import redis.asyncio as aioredis
import structlog
from aiogram import BaseMiddleware
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from ..i18n import t

log = structlog.get_logger(__name__)

_THROTTLE_KEY_PREFIX = "bot:throttle:gen:"
_THROTTLE_TTL = 60  # seconds


class GenerationThrottleMiddleware(BaseMiddleware):
    """
    Allows only one generation request per user per 60 seconds.
    Uses Redis SETNX with TTL as the lock.
    """

    def __init__(self, redis: aioredis.Redis) -> None:
        self._redis = redis
        super().__init__()

    async def __call__(
        self,
        handler: Callable[[Message, dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: dict[str, Any],
    ) -> Any:
        user = event.from_user
        if user is None:
            return await handler(event, data)

        state: FSMContext | None = data.get("state")
        if state is None:
            return await handler(event, data)

        # Only throttle when user is about to trigger generation (AwaitingBioTone)
        from ..states import UserFlow

        current = await state.get_state()
        if current not in (UserFlow.AwaitingBioTone, UserFlow.Generating):
            return await handler(event, data)

        key = f"{_THROTTLE_KEY_PREFIX}{user.id}"
        acquired = await self._redis.set(key, "1", nx=True, ex=_THROTTLE_TTL)

        if not acquired:
            log.info("throttle_blocked", telegram_id=user.id)
            await event.answer(t("throttle_hit"))
            return None

        return await handler(event, data)

    async def release(self, telegram_id: int) -> None:
        """Call this after generation completes or fails to unblock the user early."""
        key = f"{_THROTTLE_KEY_PREFIX}{telegram_id}"
        await self._redis.delete(key)
