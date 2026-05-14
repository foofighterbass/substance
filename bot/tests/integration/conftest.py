"""
Bot integration test fixtures.

Uses:
- fakeredis for FSM storage (no real Redis needed)
- respx for mocking backend HTTP calls at the HTTP boundary
- aiogram MemoryStorage for FSM state

pytest markers:
    integration — tests that exercise full handler flow
"""

from __future__ import annotations

import os
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock

import pytest
import respx
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

os.environ.setdefault("BOT_TOKEN", "0000:test")
os.environ.setdefault("BACKEND_URL", "http://backend.test")
os.environ.setdefault("BACKEND_INTERNAL_TOKEN", "test-internal-token")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/9")


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "integration: bot handler integration tests with fakeredis FSM storage",
    )


# ---------------------------------------------------------------------------
# aiogram Bot + Dispatcher stubs
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_bot() -> Bot:
    """Minimal Bot mock — only methods called in tests need to be set up."""
    bot = MagicMock(spec=Bot)
    bot.id = 42
    bot.send_message = AsyncMock()
    bot.send_media_group = AsyncMock()
    bot.get_file = AsyncMock()
    bot.download_file = AsyncMock()
    bot.send_invoice = AsyncMock()
    bot.answer_pre_checkout_query = AsyncMock()
    return bot


@pytest.fixture
def storage() -> MemoryStorage:
    """In-memory FSM storage — equivalent to fakeredis for state purposes."""
    return MemoryStorage()


@pytest.fixture
def dp(storage: MemoryStorage) -> Dispatcher:
    """Dispatcher configured with all bot routers."""
    from bot.handlers import archetype, bio_inputs, delivery, face_upload, generation, payments, start

    dispatcher = Dispatcher(storage=storage)
    dispatcher.include_router(start.router)
    dispatcher.include_router(face_upload.router)
    dispatcher.include_router(archetype.router)
    dispatcher.include_router(bio_inputs.router)
    dispatcher.include_router(payments.router)
    return dispatcher


# ---------------------------------------------------------------------------
# respx mock transport for backend API
# ---------------------------------------------------------------------------


@pytest.fixture
def backend_mock():
    """
    Context-managed respx router that intercepts all HTTP calls to
    http://backend.test. Tests configure routes inside the fixture.
    """
    with respx.mock(base_url="http://backend.test", assert_all_called=False) as mock:
        yield mock


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_user_object(
    user_id: int = 111,
    username: str = "testuser",
    first_name: str = "Test",
    language_code: str = "ru",
):
    """Build a minimal aiogram User-like object (MagicMock)."""
    user = MagicMock()
    user.id = user_id
    user.username = username
    user.first_name = first_name
    user.language_code = language_code
    return user


def make_message(
    text: str | None = None,
    user_id: int = 111,
    chat_id: int = 111,
    photo=None,
    video_note=None,
    successful_payment=None,
) -> MagicMock:
    """Build a minimal aiogram Message mock."""
    from aiogram.types import Chat, Message, User

    msg = MagicMock(spec=Message)
    msg.text = text
    msg.photo = photo
    msg.video_note = video_note
    msg.successful_payment = successful_payment
    msg.from_user = make_user_object(user_id=user_id)
    msg.chat = MagicMock()
    msg.chat.id = chat_id
    msg.answer = AsyncMock()
    msg.edit_reply_markup = AsyncMock()
    return msg


def make_callback(
    data: str,
    user_id: int = 111,
    message: MagicMock | None = None,
) -> MagicMock:
    from aiogram.types import CallbackQuery

    cb = MagicMock(spec=CallbackQuery)
    cb.data = data
    cb.from_user = make_user_object(user_id=user_id)
    cb.message = message or make_message(user_id=user_id)
    cb.answer = AsyncMock()
    return cb
