import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select

from src.api.deps import require_internal_token
from src.api.schemas import FaceUploadOut
from src.shared import s3 as s3_client
from src.shared.config import get_settings
from src.shared.db import DbSession
from src.shared.models.upload import FaceUpload, UploadSource
from src.shared.models.user import User

router = APIRouter(
    prefix="/v1/uploads", tags=["uploads"], dependencies=[Depends(require_internal_token)]
)

_MAX_BYTES = 20 * 1024 * 1024  # 20 MB Telegram limit
_ALLOWED_CT = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "video/mp4",
    "video/quicktime",
    "application/octet-stream",
}


@router.post("/face", response_model=FaceUploadOut, status_code=status.HTTP_201_CREATED)
async def upload_face(
    session: DbSession,
    user_id: int = Form(...),
    source: UploadSource = Form(...),
    file: UploadFile = File(...),
) -> FaceUpload:
    user = (await session.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")
    if user.consent_biometric_at is None:
        raise HTTPException(status_code=403, detail="biometric consent required")

    content_type = file.content_type or "application/octet-stream"
    if content_type not in _ALLOWED_CT:
        raise HTTPException(status_code=415, detail=f"unsupported content_type: {content_type}")

    body = await file.read()
    if not body:
        raise HTTPException(status_code=400, detail="empty file")
    if len(body) > _MAX_BYTES:
        raise HTTPException(status_code=413, detail="file too large")

    settings = get_settings()
    upload_id = uuid.uuid4()
    ext = {
        "image/jpeg": "jpg",
        "image/png": "png",
        "image/webp": "webp",
        "video/mp4": "mp4",
        "video/quicktime": "mov",
    }.get(content_type, "bin")
    s3_key = f"faces/{user_id}/{upload_id}.{ext}"

    await s3_client.upload_bytes(
        key=s3_key,
        data=body,
        bucket=settings.s3_bucket_uploads,
        content_type=content_type,
    )

    now = datetime.now(timezone.utc)
    upload = FaceUpload(
        id=upload_id,
        user_id=user_id,
        s3_key=s3_key,
        content_type=content_type,
        source=source,
        received_at=now,
        expires_at=now + timedelta(seconds=settings.face_upload_ttl_seconds),
    )
    session.add(upload)
    await session.flush()
    return upload
