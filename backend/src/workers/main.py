from arq.connections import RedisSettings
from arq.cron import cron

from src.shared.config import get_settings
from src.shared.logging import configure_logging
from src.workers.tasks import (
    cleanup_expired_faces_task,
    generate_images_task,
    notify_bot_task,
)


async def startup(ctx: dict) -> None:
    settings = get_settings()
    configure_logging(json_logs=settings.app_env != "development")


_settings = get_settings()


class WorkerSettings:
    functions = [generate_images_task, notify_bot_task]
    cron_jobs = [cron(cleanup_expired_faces_task, minute={0, 15, 30, 45})]
    on_startup = startup
    max_jobs = 4
    job_timeout = 300
    redis_settings = RedisSettings.from_dsn(
        str(_settings.arq_redis_url or _settings.redis_url)
    )
