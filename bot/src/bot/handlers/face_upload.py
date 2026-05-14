from __future__ import annotations

from aiogram import Bot, Router
from aiogram.fsm.context import FSMContext
from aiogram.filters import StateFilter
from aiogram.types import Message
import structlog

from ..backend_client import BackendError, backend
from ..i18n import t
from ..states import UserFlow
from .archetype import send_archetype_prompt

router = Router(name="face_upload")
log = structlog.get_logger(__name__)

_MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB
_MIN_VIDEO_DURATION = 3  # seconds
_MAX_VIDEO_DURATION = 60  # seconds


async def _check_consent(state: FSMContext) -> bool:
    data = await state.get_data()
    return bool(data.get("consent_given"))


@router.message(StateFilter(UserFlow.AwaitingFace), lambda m: m.video_note is not None)
async def handle_video_note(message: Message, bot: Bot, state: FSMContext) -> None:
    if not await _check_consent(state):
        await message.answer(t("consent_required"))
        return

    video = message.video_note
    assert video is not None

    if video.duration < _MIN_VIDEO_DURATION:
        await message.answer(t("face_video_too_short"))
        return
    if video.duration > _MAX_VIDEO_DURATION:
        await message.answer(t("face_video_too_long"))
        return
    if video.file_size and video.file_size > _MAX_FILE_SIZE:
        await message.answer(t("face_upload_too_large"))
        return

    await message.answer(t("face_upload_processing"))
    await _download_and_upload(
        message=message,
        bot=bot,
        state=state,
        file_id=video.file_id,
        source="video_note",
        content_type="video/mp4",
    )


@router.message(StateFilter(UserFlow.AwaitingFace), lambda m: m.photo is not None)
async def handle_photo(message: Message, bot: Bot, state: FSMContext) -> None:
    if not await _check_consent(state):
        await message.answer(t("consent_required"))
        return

    # Telegram sends multiple sizes — take the largest (last in list)
    photo = message.photo[-1]  # type: ignore[index]

    if photo.file_size and photo.file_size > _MAX_FILE_SIZE:
        await message.answer(t("face_upload_too_large"))
        return

    await message.answer(t("face_upload_processing"))
    await _download_and_upload(
        message=message,
        bot=bot,
        state=state,
        file_id=photo.file_id,
        source="photo",
        content_type="image/jpeg",
    )


async def _download_and_upload(
    message: Message,
    bot: Bot,
    state: FSMContext,
    file_id: str,
    source: str,
    content_type: str,
) -> None:
    data = await state.get_data()
    telegram_id: int = data.get("telegram_id") or message.from_user.id  # type: ignore[union-attr]
    user_db_id: int | None = data.get("user_db_id")
    if user_db_id is None:
        log.error("face_no_user_db_id", telegram_id=telegram_id)
        await message.answer(t("consent_required"))
        return

    log.info("face_download_start", telegram_id=telegram_id, source=source)

    try:
        tg_file = await bot.get_file(file_id)
        file_bytes_io = await bot.download_file(tg_file.file_path)  # type: ignore[arg-type]
        file_bytes = file_bytes_io.read()  # type: ignore[union-attr]
    except Exception as exc:
        log.error("face_download_error", telegram_id=telegram_id, error=str(exc))
        await message.answer(t("face_upload_error"))
        return

    try:
        upload_id = await backend.upload_face(
            user_id=user_db_id,
            file_bytes=file_bytes,
            source=source,
            content_type=content_type,
        )
    except BackendError as exc:
        log.error("face_backend_upload_error", telegram_id=telegram_id, status=exc.status)
        await message.answer(t("face_upload_error"))
        return

    log.info("face_uploaded", telegram_id=telegram_id, upload_id=upload_id)
    await state.update_data(upload_id=upload_id)
    await state.set_state(UserFlow.AwaitingArchetype)
    await send_archetype_prompt(message)
