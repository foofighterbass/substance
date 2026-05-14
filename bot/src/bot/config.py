from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    bot_token: str = Field(..., description="Telegram Bot API token")
    bot_webhook_url: str = Field("", description="Public HTTPS URL for webhook (empty = polling)")
    bot_webhook_secret: str = Field("", description="Webhook secret token for request validation")

    backend_url: str = Field(..., description="Internal base URL of the backend API")
    backend_internal_token: str = Field(..., description="Shared secret for bot→backend requests")

    redis_url: str = Field("redis://localhost:6379/0", description="Redis connection URL")

    log_level: str = Field("INFO", description="Logging level: DEBUG, INFO, WARNING, ERROR")

    @property
    def use_webhook(self) -> bool:
        return bool(self.bot_webhook_url)


settings = Settings()  # type: ignore[call-arg]
