import pytest
import respx
from httpx import Response

from bot.backend_client import BackendClient, BackendError


@pytest.mark.asyncio
async def test_upsert_user_sends_internal_token() -> None:
    async with respx.mock(assert_all_called=True) as router:
        route = router.post("http://backend.test/v1/users/upsert").mock(
            return_value=Response(200, json={"id": 42, "telegram_id": 1, "username": "x",
                                              "first_name": "X", "language_code": "ru",
                                              "consent_biometric_at": None,
                                              "created_at": "2026-05-14T00:00:00Z"})
        )
        client = BackendClient()
        result = await client.upsert_user(
            telegram_id=1, username="x", first_name="X", language_code="ru",
            consent_biometric=True,
        )
        await client.close()

        assert result["id"] == 42
        assert route.calls[0].request.headers["x-internal-token"] == "test-internal-token"


@pytest.mark.asyncio
async def test_upsert_user_raises_on_4xx() -> None:
    async with respx.mock(assert_all_called=True) as router:
        router.post("http://backend.test/v1/users/upsert").mock(
            return_value=Response(403, text="forbidden")
        )
        client = BackendClient()
        with pytest.raises(BackendError) as exc_info:
            await client.upsert_user(
                telegram_id=1, username=None, first_name=None, language_code=None,
                consent_biometric=False,
            )
        await client.close()
        assert exc_info.value.status == 403


@pytest.mark.asyncio
async def test_create_generation_passes_face_upload_id() -> None:
    async with respx.mock(assert_all_called=True) as router:
        route = router.post("http://backend.test/v1/generations").mock(
            return_value=Response(201, json={
                "id": "11111111-1111-1111-1111-111111111111",
                "user_id": 42, "status": "queued", "provider": None, "model_id": None,
                "cost_usd": None, "created_at": "2026-05-14T00:00:00Z",
                "started_at": None, "finished_at": None, "error": None, "results": [],
            })
        )
        client = BackendClient()
        job_id = await client.create_generation(
            user_id=42, face_upload_id="abc", archetype="student", n_images=4,
        )
        await client.close()

        assert job_id == "11111111-1111-1111-1111-111111111111"
        sent = route.calls[0].request
        assert b'"face_upload_id"' in sent.content
