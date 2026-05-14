from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.api.routers import (
    admin_auth,
    admin_generations,
    admin_stats,
    admin_users,
    bio,
    generations,
    health,
    payments,
    uploads,
    users,
)
from src.shared.config import get_settings
from src.shared.logging import configure_logging, get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(json_logs=settings.app_env != "development")
    logger.info("api.startup", env=settings.app_env)
    yield
    logger.info("api.shutdown")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Dating Booster Backend",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.include_router(health.router)
    app.include_router(users.router)
    app.include_router(uploads.router)
    app.include_router(generations.router)
    app.include_router(bio.router)
    app.include_router(payments.router)
    app.include_router(admin_auth.router)
    app.include_router(admin_users.router)
    app.include_router(admin_generations.router)
    app.include_router(admin_stats.router)
    return app


app = create_app()
