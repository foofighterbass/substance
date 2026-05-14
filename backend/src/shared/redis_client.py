import json
from functools import lru_cache

from redis.asyncio import Redis

from src.shared.config import get_settings

BOT_NOTIFY_CHANNEL = "bot:notify"


@lru_cache(maxsize=1)
def get_redis() -> Redis:
    settings = get_settings()
    return Redis.from_url(str(settings.redis_url), decode_responses=True)


async def publish_bot_notification(telegram_id: int, job_id: str, status: str) -> None:
    """
    Publish a job-completion notification for the bot to consume.
    Payload is JSON so we can extend it later (e.g. attach error message).
    """
    r = get_redis()
    payload = json.dumps({"telegram_id": telegram_id, "job_id": job_id, "status": status})
    await r.publish(BOT_NOTIFY_CHANNEL, payload)
