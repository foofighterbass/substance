"""
Replicate provider stub.
TODO: implement once ai-image-engineer publishes /docs/image-gen/integration-spec.md
"""

from src.integrations.image_gen.base import (
    GenerationRequest,
    GenerationResponse,
    ImageGenProvider,
)
from src.shared.logging import get_logger

logger = get_logger(__name__)


class ReplicateProvider(ImageGenProvider):
    def __init__(self, api_token: str = ""):
        self._api_token = api_token

    @property
    def provider_name(self) -> str:
        return "replicate"

    async def generate(self, request: GenerationRequest) -> GenerationResponse:
        raise NotImplementedError(
            "Replicate integration not yet implemented — see TODO in integration-spec.md"
        )

    async def health_check(self) -> bool:
        raise NotImplementedError("Replicate health check not yet implemented")
