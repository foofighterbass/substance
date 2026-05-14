from __future__ import annotations

import asyncio
import logging
import sys

import redis.asyncio as aioredis
import structlog
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.redis import RedisStorage

from .backend_client import backend
from .config import settings
from .handlers import (
    archetype_router,
    bio_inputs_router,
    delivery_router,
    errors_router,
    face_upload_router,
    generation_router,
    payments_router,
    start_router,
)
from .middleware import StructlogMiddleware
from .notify_listener import run_notify_listener


def _configure_logging() -> None:
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(message)s",
        stream=sys.stdout,
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, settings.log_level.upper(), logging.INFO)
        ),
        cache_logger_on_first_use=True,
    )


def _build_dispatcher(storage: RedisStorage) -> Dispatcher:
    dp = Dispatcher(storage=storage)
    dp.update.outer_middleware(StructlogMiddleware())

    dp.include_router(start_router)
    dp.include_router(face_upload_router)
    dp.include_router(archetype_router)
    dp.include_router(bio_inputs_router)
    dp.include_router(generation_router)
    dp.include_router(delivery_router)
    dp.include_router(payments_router)
    dp.include_router(errors_router)
    return dp


async def main() -> None:
    _configure_logging()
    log = structlog.get_logger("bot.main")

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    storage = RedisStorage(redis=redis)
    dp = _build_dispatcher(storage)

    me = await bot.get_me()
    log.info("bot.starting", username=me.username, mode="webhook" if settings.use_webhook else "polling")

    stop_event = asyncio.Event()
    listener_task = asyncio.create_task(
        run_notify_listener(
            redis_url=settings.redis_url,
            bot=bot,
            storage=storage,
            bot_id=me.id,
            stop_event=stop_event,
        ),
        name="notify_listener",
    )

    try:
        if settings.use_webhook:
            from aiohttp import web
            from aiogram.webhook.aiohttp_server import (
                SimpleRequestHandler,
                setup_application,
            )

            await bot.set_webhook(
                url=settings.bot_webhook_url,
                secret_token=settings.bot_webhook_secret or None,
                drop_pending_updates=False,
            )

            app = web.Application()
            SimpleRequestHandler(
                dispatcher=dp,
                bot=bot,
                secret_token=settings.bot_webhook_secret or None,
            ).register(app, path="/webhook")
            setup_application(app, dp, bot=bot)

            runner = web.AppRunner(app)
            await runner.setup()
            site = web.TCPSite(runner, host="0.0.0.0", port=8080)
            await site.start()
            log.info("bot.webhook_listening", port=8080)

            await stop_event.wait()
            await runner.cleanup()
        else:
            await bot.delete_webhook(drop_pending_updates=False)
            await dp.start_polling(bot, handle_signals=False)
    finally:
        stop_event.set()
        await listener_task
        await backend.close()
        await bot.session.close()
        await redis.close()
        log.info("bot.stopped")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
