from __future__ import annotations

from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
import structlog

from ..backend_client import BackendError, backend
from ..i18n import t
from ..states import UserFlow

router = Router(name="generation")
log = structlog.get_logger(__name__)


async def trigger_generation(message: Message, state: FSMContext) -> None:
    """
    Called after all bio inputs are collected.
    Submits job to backend, sets FSM to Generating.
    """
    data = await state.get_data()
    telegram_id: int = data["telegram_id"]
    user_db_id: int = data["user_db_id"]
    upload_id: str = data["upload_id"]
    archetype: str = data["archetype"]

    bio_inputs = {
        "age": data.get("bio_age"),
        "profession": data.get("bio_profession"),
        "facts": data.get("bio_facts"),
        "tone": data.get("bio_tone"),
    }

    try:
        job_id = await backend.create_generation(
            user_id=user_db_id,
            face_upload_id=upload_id,
            archetype=archetype,
            n_images=4,
        )
        bio_text = await backend.generate_bio(
            user_id=user_db_id,
            archetype=archetype,
            inputs=bio_inputs,
        )
    except BackendError as exc:
        log.error("generation_trigger_error", telegram_id=telegram_id, status=exc.status)
        await state.clear()
        await message.answer(t("backend_error"))
        return

    log.info("generation_started", telegram_id=telegram_id, job_id=job_id)
    await state.update_data(job_id=job_id, bio_text=bio_text)
    await state.set_state(UserFlow.Generating)
    await message.answer(t("generation_started"))
