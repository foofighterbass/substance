"""
Stub endpoint for bio generation on MVP. Returns a placeholder so the bot can wire up the flow.
Real LLM integration happens in v2 — see /docs/copywriting/bio-constructor.md for the prompt design.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from src.api.deps import require_internal_token
from src.api.schemas import BioGenerateIn, BioGenerateOut
from src.shared.db import DbSession
from src.shared.models.generation import BioGeneration
from src.shared.models.user import User

router = APIRouter(prefix="/v1/bio", tags=["bio"], dependencies=[Depends(require_internal_token)])


_STUB_TEMPLATES = {
    "ironic": (
        "{first_name}, {age}. {job}. На выходных {weekend}. "
        "По выходным {hobby}. Если узнаёшь себя — заходи."
    ),
    "earnest": (
        "{first_name}, {age}. {job}. Люблю {hobby}, на выходных обычно {weekend}. "
        "Ищу разговор, который не хочется заканчивать."
    ),
    "dry": (
        "{age}, {city_or_job}. {hobby}. Без долгих переписок."
    ),
}


@router.post("/generate", response_model=BioGenerateOut)
async def generate_bio(payload: BioGenerateIn, session: DbSession) -> BioGenerateOut:
    user = (
        await session.execute(select(User).where(User.id == payload.user_id))
    ).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")

    inputs = payload.inputs or {}
    tone = inputs.get("tone", "ironic")
    template = _STUB_TEMPLATES.get(tone, _STUB_TEMPLATES["ironic"])
    rendered = template.format(
        first_name=inputs.get("first_name", user.first_name or ""),
        age=inputs.get("age", "—"),
        job=inputs.get("job", "что-то делаю"),
        hobby=inputs.get("hobby", "что-то нравится"),
        weekend=inputs.get("weekend", "где-то гуляю"),
        city_or_job=inputs.get("city", inputs.get("job", "")),
    )

    bio = BioGeneration(
        id=uuid.uuid4(),
        user_id=payload.user_id,
        archetype=payload.archetype,
        inputs=inputs,
        output_text=rendered,
    )
    session.add(bio)
    await session.flush()
    return BioGenerateOut(id=bio.id, text=rendered)
