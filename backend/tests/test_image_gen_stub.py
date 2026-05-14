import uuid

import pytest

from src.integrations.image_gen.base import GenerationRequest
from src.integrations.image_gen.fal import FalProvider


@pytest.mark.asyncio
async def test_fal_stub_returns_placeholder_when_no_api_key() -> None:
    provider = FalProvider(api_key="")
    request = GenerationRequest(
        job_id=uuid.uuid4(),
        face_image_bytes=b"fake",
        face_content_type="image/jpeg",
        prompt="test",
        n_images=2,
    )
    response = await provider.generate(request)
    assert response.provider == "fal"
    assert len(response.images) == 2
    assert response.images[0].image_bytes.startswith(b"\xff\xd8\xff")


@pytest.mark.asyncio
async def test_fal_real_path_not_implemented() -> None:
    provider = FalProvider(api_key="some-key")
    request = GenerationRequest(
        job_id=uuid.uuid4(),
        face_image_bytes=b"fake",
        face_content_type="image/jpeg",
        prompt="test",
    )
    with pytest.raises(NotImplementedError):
        await provider.generate(request)
