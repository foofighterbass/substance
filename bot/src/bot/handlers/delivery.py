from __future__ import annotations

import httpx
import structlog
from aiogram import Bot, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.types import BufferedInputFile, InputMediaPhoto

from ..i18n import t
from ..states import UserFlow

router = Router(name="delivery")
log = structlog.get_logger(__name__)


async def deliver_results(
    bot: Bot,
    storage,  # FSMContext storage
    telegram_id: int,
    job_id: str,
    image_urls: list[str],
    bio_text: str,
    bot_id: int,
) -> None:
    """
    Called from notify_listener when backend reports job completion.
    Sends media group + bio caption, then sets FSM to Done.
    """
    log.info("deliver_results_start", telegram_id=telegram_id, job_id=job_id)

    if not image_urls:
        log.error("deliver_no_images", telegram_id=telegram_id, job_id=job_id)
        await bot.send_message(telegram_id, t("generation_failed"))
        return

    # Download bytes from presigned URLs ourselves — internal S3 URLs
    # (http://minio:9000/...) are not reachable from Telegram's CDN.
    media: list[InputMediaPhoto] = []
    async with httpx.AsyncClient(timeout=30.0) as client:
        for i, url in enumerate(image_urls[:6]):
            try:
                resp = await client.get(url)
                resp.raise_for_status()
            except Exception as exc:
                log.error("deliver_fetch_error", url=url, error=str(exc))
                continue
            file = BufferedInputFile(resp.content, filename=f"image_{i + 1}.jpg")
            caption = t("delivery_bio_caption") if i == 0 else None
            media.append(InputMediaPhoto(media=file, caption=caption))

    if not media:
        log.error("deliver_all_fetch_failed", telegram_id=telegram_id, job_id=job_id)
        await bot.send_message(telegram_id, t("generation_failed"))
        return

    await bot.send_media_group(telegram_id, media=media)

    # Bio as a separate message so it is easy to copy
    if bio_text:
        await bot.send_message(telegram_id, bio_text)
    await bot.send_message(telegram_id, t("delivery_done"))

    # Clear FSM state — generation is complete
    key = StorageKey(bot_id=bot_id, chat_id=telegram_id, user_id=telegram_id)
    ctx = FSMContext(storage=storage, key=key)
    await ctx.set_state(UserFlow.Done)
    log.info("deliver_results_done", telegram_id=telegram_id, job_id=job_id)


async def deliver_failure(
    bot: Bot,
    storage,
    telegram_id: int,
    job_id: str,
    bot_id: int,
) -> None:
    log.error("deliver_failure", telegram_id=telegram_id, job_id=job_id)
    await bot.send_message(telegram_id, t("generation_failed"))

    key = StorageKey(bot_id=bot_id, chat_id=telegram_id, user_id=telegram_id)
    ctx = FSMContext(storage=storage, key=key)
    await ctx.clear()
