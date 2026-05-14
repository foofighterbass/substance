"""
Abstract interface for image generation providers.
Concrete implementations: fal.py, replicate.py.
See also: /docs/image-gen/integration-spec.md (TODO: ai-image-engineer fills this in)
"""

import abc
import uuid
from dataclasses import dataclass, field


@dataclass
class GenerationRequest:
    job_id: uuid.UUID
    face_image_bytes: bytes
    face_content_type: str
    prompt: str
    negative_prompt: str = ""
    n_images: int = 1
    width: int = 768
    height: int = 1024
    seed: int | None = None
    extra_params: dict = field(default_factory=dict)


@dataclass
class GeneratedImage:
    image_bytes: bytes
    content_type: str = "image/jpeg"
    width: int | None = None
    height: int | None = None
    seed: int | None = None
    provider_metadata: dict = field(default_factory=dict)


@dataclass
class GenerationResponse:
    job_id: uuid.UUID
    images: list[GeneratedImage]
    cost_usd: float | None = None
    provider: str = ""
    model_id: str = ""


class ImageGenProvider(abc.ABC):
    """
    Base class for image generation providers.
    All I/O is async. Implementations must be stateless — create one instance per application
    and call generate() concurrently.
    """

    @abc.abstractmethod
    async def generate(self, request: GenerationRequest) -> GenerationResponse:
        """
        Submit a face-preserving generation request and await results.
        Must raise ImageGenError on provider-side failure after retries.
        Cost in USD (may be 0.0 if unknown) must be populated in the response.
        """

    @abc.abstractmethod
    async def health_check(self) -> bool:
        """Return True if the provider API is reachable."""

    @property
    @abc.abstractmethod
    def provider_name(self) -> str:
        """Short identifier, e.g. 'fal' or 'replicate'."""


class ImageGenError(Exception):
    """Raised when a provider returns an unrecoverable error."""

    def __init__(self, message: str, provider: str, retryable: bool = False):
        super().__init__(message)
        self.provider = provider
        self.retryable = retryable
