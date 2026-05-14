from functools import lru_cache

from src.integrations.image_gen.base import ImageGenProvider
from src.shared.config import get_settings


@lru_cache(maxsize=1)
def get_image_gen_provider() -> ImageGenProvider:
    settings = get_settings()
    if settings.image_gen_primary == "fal":
        from src.integrations.image_gen.fal import FalProvider

        return FalProvider(api_key=settings.fal_api_key)
    if settings.image_gen_primary == "replicate":
        from src.integrations.image_gen.replicate import ReplicateProvider

        return ReplicateProvider(api_token=settings.replicate_api_token)
    raise ValueError(f"Unknown IMAGE_GEN_PRIMARY: {settings.image_gen_primary}")
