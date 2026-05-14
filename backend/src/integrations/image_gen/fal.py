"""
fal.ai provider stub.
TODO: implement once ai-image-engineer publishes /docs/image-gen/integration-spec.md
"""

import hashlib
import io
import uuid

from PIL import Image, ImageDraw

from src.integrations.image_gen.base import (
    GenerationRequest,
    GenerationResponse,
    ImageGenError,
    ImageGenProvider,
)
from src.shared.logging import get_logger

logger = get_logger(__name__)


def _make_placeholder_jpeg(seed_token: str, width: int = 768, height: int = 1024) -> bytes:
    """Generate a deterministic solid-colour JPEG with the seed token as a label."""
    digest = hashlib.md5(seed_token.encode()).digest()
    color = (digest[0], digest[1], digest[2])
    img = Image.new("RGB", (width, height), color=color)
    draw = ImageDraw.Draw(img)
    draw.text((40, 40), f"STUB\n{seed_token[:8]}", fill=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


class FalProvider(ImageGenProvider):
    """
    Stub implementation. Raises NotImplementedError in production mode.
    In mock mode (no API key configured) returns a placeholder image.
    """

    def __init__(self, api_key: str = ""):
        self._api_key = api_key

    @property
    def provider_name(self) -> str:
        return "fal"

    async def generate(self, request: GenerationRequest) -> GenerationResponse:
        if not self._api_key:
            logger.warning("fal.stub_response", job_id=str(request.job_id))
            from src.integrations.image_gen.base import GeneratedImage

            images = []
            for i in range(request.n_images):
                seed_token = f"{request.job_id}:{i}"
                images.append(
                    GeneratedImage(
                        image_bytes=_make_placeholder_jpeg(seed_token, request.width, request.height),
                        content_type="image/jpeg",
                        width=request.width,
                        height=request.height,
                        seed=i,
                        provider_metadata={"stub": True},
                    )
                )
            return GenerationResponse(
                job_id=request.job_id,
                images=images,
                cost_usd=0.0,
                provider=self.provider_name,
                model_id="stub",
            )
        raise NotImplementedError("fal.ai integration not yet implemented — see TODO in integration-spec.md")

    async def health_check(self) -> bool:
        if not self._api_key:
            return True
        raise NotImplementedError("fal.ai health check not yet implemented")
