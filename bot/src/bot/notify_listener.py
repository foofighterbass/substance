"""
Listens on Redis pubsub channel `bot:notify` for backend job-completion events.
Payload: JSON {"telegram_id": int, "job_id": str, "status": "succeeded" | "failed"}.
"""

from __future__ import annotations

import asyncio
import json

import redis.asyncio as aioredis
import structlog
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage

from .backend_client import BackendError, backend
from .handlers.delivery import deliver_failure, deliver_results

log = structlog.get_logger(__name__)

CHANNEL = "bot:notify"


async def run_notify_listener(
    redis_url: str,
    bot: Bot,
    storage: BaseStorage,
    bot_id: int,
    stop_event: asyncio.Event,
) -> None:
    redis = aioredis.from_url(redis_url, decode_responses=True)
    pubsub = redis.pubsub()
    await pubsub.subscribe(CHANNEL)
    log.info("notify_listener.subscribed", channel=CHANNEL)

    try:
        while not stop_event.is_set():
            try:
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log.error("notify_listener.receive_error", error=str(exc))
                await asyncio.sleep(1)
                continue

            if message is None:
                continue

            try:
                await _handle_message(message, bot, storage, bot_id)
            except Exception as exc:
                log.error("notify_listener.handle_error", error=str(exc), exc_info=True)
    finally:
        await pubsub.unsubscribe(CHANNEL)
        await pubsub.close()
        await redis.close()
        log.info("notify_listener.stopped")


async def _handle_message(message: dict, bot: Bot, storage: BaseStorage, bot_id: int) -> None:
    raw = message.get("data")
    if not raw:
        return
    try:
        payload = json.loads(raw)
        telegram_id = int(payload["telegram_id"])
        job_id = str(payload["job_id"])
        status = str(payload["status"])
    except (json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
        log.error("notify_listener.bad_payload", error=str(exc), raw=str(raw)[:200])
        return

    log.info("notify_listener.received", telegram_id=telegram_id, job_id=job_id, status=status)

    if status != "succeeded":
        await deliver_failure(bot, storage, telegram_id, job_id, bot_id)
        return

    try:
        gen = await backend.get_generation(job_id)
    except BackendError as exc:
        log.error("notify_listener.fetch_error", job_id=job_id, status_code=exc.status)
        await deliver_failure(bot, storage, telegram_id, job_id, bot_id)
        return

    image_urls = [r.get("presigned_url") for r in gen.get("results", []) if r.get("presigned_url")]
    if not image_urls:
        log.error("notify_listener.no_urls", job_id=job_id)
        await deliver_failure(bot, storage, telegram_id, job_id, bot_id)
        return

    bio_text = ""  # bio is delivered as part of the flow; placeholder for future combined payload
    await deliver_results(
        bot=bot,
        storage=storage,
        telegram_id=telegram_id,
        job_id=job_id,
        image_urls=image_urls,
        bio_text=bio_text,
        bot_id=bot_id,
    )
