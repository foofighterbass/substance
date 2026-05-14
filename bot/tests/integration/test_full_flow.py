"""
Bot integration tests: full user flow from /start to results delivery.

All backend HTTP calls are intercepted by respx.
FSM state is stored in MemoryStorage (no Redis needed).
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import respx
from httpx import Response
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey

from tests.integration.conftest import make_callback, make_message

pytestmark = pytest.mark.integration


def _storage_key(user_id: int = 111, bot_id: int = 42) -> StorageKey:
    return StorageKey(bot_id=bot_id, chat_id=user_id, user_id=user_id)


async def _get_fsm_state(storage, user_id: int = 111, bot_id: int = 42):
    key = _storage_key(user_id=user_id, bot_id=bot_id)
    ctx = FSMContext(storage=storage, key=key)
    return await ctx.get_state(), await ctx.get_data()


# ---------------------------------------------------------------------------
# /start → consent → AwaitingFace
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_start_shows_consent_keyboard(mock_bot, storage) -> None:
    from bot.handlers.start import cmd_start
    from bot.states import UserFlow

    msg = make_message(text="/start")
    state_key = _storage_key()
    ctx = FSMContext(storage=storage, key=state_key)

    await cmd_start(msg, ctx)

    msg.answer.assert_called_once()
    call_args = msg.answer.call_args
    assert call_args.kwargs.get("reply_markup") is not None


@pytest.mark.asyncio
async def test_consent_button_upserts_user_and_sets_awaiting_face(
    mock_bot, storage, backend_mock
) -> None:
    from bot.handlers.start import cb_consent_accept
    from bot.states import UserFlow

    backend_mock.post("/v1/users/upsert").mock(
        return_value=Response(
            200,
            json={"id": 99, "telegram_id": 111, "consent_biometric_at": "2026-01-01T00:00:00Z",
                  "username": "t", "first_name": "T", "language_code": "ru", "created_at": "2026-01-01T00:00:00Z"},
        )
    )

    cb = make_callback(data="consent:accept", user_id=111)
    state_key = _storage_key()
    ctx = FSMContext(storage=storage, key=state_key)

    with patch("bot.handlers.start.backend") as mock_backend:
        mock_backend.upsert_user = AsyncMock(
            return_value={"id": 99, "telegram_id": 111, "consent_biometric_at": "2026-01-01T00:00:00Z"}
        )
        await cb_consent_accept(cb, ctx)

    state = await ctx.get_state()
    assert state == UserFlow.AwaitingFace.state

    data = await ctx.get_data()
    assert data["consent_given"] is True
    assert data["user_db_id"] == 99


# ---------------------------------------------------------------------------
# photo → AwaitingArchetype
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_photo_upload_transitions_to_awaiting_archetype(
    mock_bot, storage
) -> None:
    from bot.handlers.face_upload import handle_photo
    from bot.states import UserFlow

    state_key = _storage_key()
    ctx = FSMContext(storage=storage, key=state_key)
    await ctx.update_data(consent_given=True, user_db_id=99, telegram_id=111)
    await ctx.set_state(UserFlow.AwaitingFace)

    # Build a fake photo message
    photo_size = MagicMock()
    photo_size.file_id = "file_abc"
    photo_size.file_size = 100_000
    msg = make_message(user_id=111, photo=[photo_size])

    fake_file = MagicMock()
    fake_file.file_path = "photos/test.jpg"
    mock_bot.get_file = AsyncMock(return_value=fake_file)
    fake_bytes_io = MagicMock()
    fake_bytes_io.read = MagicMock(return_value=b"\xff\xd8\xff\xd9")
    mock_bot.download_file = AsyncMock(return_value=fake_bytes_io)

    with patch("bot.handlers.face_upload.backend") as mock_backend:
        mock_backend.upload_face = AsyncMock(return_value="upload-uuid-123")
        await handle_photo(msg, mock_bot, ctx)

    state = await ctx.get_state()
    assert state == UserFlow.AwaitingArchetype.state

    data = await ctx.get_data()
    assert data["upload_id"] == "upload-uuid-123"


# ---------------------------------------------------------------------------
# archetype:student → AwaitingBioAge
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_archetype_student_transitions_to_awaiting_bio_age(
    storage,
) -> None:
    from bot.handlers.archetype import cb_archetype_chosen
    from bot.states import UserFlow

    state_key = _storage_key()
    ctx = FSMContext(storage=storage, key=state_key)
    await ctx.set_state(UserFlow.AwaitingArchetype)

    cb = make_callback(data="archetype:student", user_id=111)

    await cb_archetype_chosen(cb, ctx)

    state = await ctx.get_state()
    assert state == UserFlow.AwaitingBioAge.state

    data = await ctx.get_data()
    assert data["archetype"] == "student"


# ---------------------------------------------------------------------------
# Bio Q&A: 4 steps → trigger_generation called
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_bio_qa_four_steps_calls_create_generation(storage) -> None:
    from bot.handlers.bio_inputs import bio_age, bio_facts, bio_profession, cb_bio_tone
    from bot.states import UserFlow

    state_key = _storage_key()
    ctx = FSMContext(storage=storage, key=state_key)
    await ctx.set_state(UserFlow.AwaitingBioAge)
    await ctx.update_data(
        consent_given=True,
        user_db_id=99,
        telegram_id=111,
        upload_id="upload-uuid-123",
        archetype="student",
    )

    # Step 1: age
    age_msg = make_message(text="25", user_id=111)
    await bio_age(age_msg, ctx)
    assert (await ctx.get_state()) == UserFlow.AwaitingBioProfession.state

    # Step 2: profession
    prof_msg = make_message(text="Developer", user_id=111)
    await bio_profession(prof_msg, ctx)
    assert (await ctx.get_state()) == UserFlow.AwaitingBioFacts.state

    # Step 3: facts
    facts_msg = make_message(text="I like hiking", user_id=111)
    await bio_facts(facts_msg, ctx)
    assert (await ctx.get_state()) == UserFlow.AwaitingBioTone.state

    # Step 4: tone callback → triggers generation
    tone_cb = make_callback(data="bio_tone:serious", user_id=111)

    with patch("bot.handlers.bio_inputs.trigger_generation") as mock_trigger:
        mock_trigger = AsyncMock()
        with patch("bot.handlers.bio_inputs.trigger_generation", mock_trigger):
            await cb_bio_tone(tone_cb, ctx)

    mock_trigger.assert_called_once()
    data = await ctx.get_data()
    assert data["bio_tone"] == "serious"


# ---------------------------------------------------------------------------
# notify_listener: succeeded → deliver_results called
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_notify_listener_succeeded_calls_deliver_results(
    mock_bot, storage
) -> None:
    import json
    from unittest.mock import patch, AsyncMock
    from bot.notify_listener import _handle_message

    job_id = "job-uuid-456"
    telegram_id = 111

    fake_gen = {
        "status": "succeeded",
        "results": [{"presigned_url": "https://s3.example.com/result.jpg"}],
    }

    message = {"data": json.dumps({"telegram_id": telegram_id, "job_id": job_id, "status": "succeeded"})}

    with patch("bot.notify_listener.backend") as mock_backend, \
         patch("bot.notify_listener.deliver_results", new_callable=AsyncMock) as mock_deliver:
        mock_backend.get_generation = AsyncMock(return_value=fake_gen)

        await _handle_message(message, mock_bot, storage, bot_id=42)

    mock_deliver.assert_called_once()
    call_kwargs = mock_deliver.call_args.kwargs
    assert call_kwargs["job_id"] == job_id
    assert call_kwargs["telegram_id"] == telegram_id
    assert "https://s3.example.com/result.jpg" in call_kwargs["image_urls"]


# ---------------------------------------------------------------------------
# notify_listener: failed → deliver_failure called
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_notify_listener_failed_calls_deliver_failure(
    mock_bot, storage
) -> None:
    import json
    from bot.notify_listener import _handle_message

    message = {
        "data": json.dumps({"telegram_id": 111, "job_id": "job-xyz", "status": "failed"})
    }

    with patch("bot.notify_listener.deliver_failure", new_callable=AsyncMock) as mock_failure:
        await _handle_message(message, mock_bot, storage, bot_id=42)

    mock_failure.assert_called_once()
    assert mock_failure.call_args.kwargs["job_id"] == "job-xyz"
