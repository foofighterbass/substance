from __future__ import annotations

import asyncio
from typing import Any

import httpx
import structlog

from .config import settings

log = structlog.get_logger(__name__)

_RETRY_ATTEMPTS = 3
_RETRY_BASE_DELAY = 1.0  # seconds


def _should_retry(exc: Exception | None, status: int | None) -> bool:
    if exc is not None:
        return True
    return status is not None and status >= 500


async def _request_with_retry(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    **kwargs: Any,
) -> httpx.Response:
    last_exc: Exception | None = None
    for attempt in range(_RETRY_ATTEMPTS):
        try:
            resp = await client.request(method, url, **kwargs)
            if resp.status_code < 500:
                return resp
            log.warning(
                "backend_5xx",
                status=resp.status_code,
                url=url,
                attempt=attempt + 1,
            )
            last_exc = None
            status = resp.status_code
        except (httpx.ConnectError, httpx.TimeoutException, httpx.RemoteProtocolError) as exc:
            log.warning("backend_network_error", error=str(exc), url=url, attempt=attempt + 1)
            last_exc = exc
            status = None

        if attempt < _RETRY_ATTEMPTS - 1:
            delay = _RETRY_BASE_DELAY * (2**attempt)
            await asyncio.sleep(delay)

    if last_exc is not None:
        raise last_exc
    # last response was a 5xx — return it so caller can handle
    return resp  # type: ignore[return-value]


class BackendClient:
    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=settings.backend_url,
            headers={
                "X-Internal-Token": settings.backend_internal_token,
                "Content-Type": "application/json",
            },
            timeout=30.0,
        )

    async def close(self) -> None:
        await self._client.aclose()

    # ------------------------------------------------------------------
    # Users
    # ------------------------------------------------------------------

    async def upsert_user(
        self,
        telegram_id: int,
        username: str | None,
        first_name: str | None,
        language_code: str | None,
        consent_biometric: bool,
    ) -> dict[str, Any]:
        payload = {
            "telegram_id": telegram_id,
            "username": username,
            "first_name": first_name,
            "language_code": language_code,
            "consent_biometric": consent_biometric,
        }
        resp = await _request_with_retry(
            self._client, "POST", "/v1/users/upsert", json=payload
        )
        if resp.status_code >= 400:
            log.error("upsert_user_failed", status=resp.status_code, telegram_id=telegram_id)
            raise BackendError(resp.status_code, resp.text)
        return resp.json()

    # ------------------------------------------------------------------
    # Face uploads
    # ------------------------------------------------------------------

    async def upload_face(
        self,
        user_id: int,
        file_bytes: bytes,
        source: str,
        content_type: str,
    ) -> str:
        """user_id is the internal users.id (from upsert_user response). Returns upload uuid."""
        filename = f"face.{source}"
        files = {"file": (filename, file_bytes, content_type)}
        data = {"user_id": str(user_id), "source": source}
        async with httpx.AsyncClient(
            base_url=settings.backend_url,
            headers={"X-Internal-Token": settings.backend_internal_token},
            timeout=60.0,
        ) as client:
            resp = await _request_with_retry(
                client, "POST", "/v1/uploads/face", files=files, data=data
            )
        if resp.status_code >= 400:
            log.error("upload_face_failed", status=resp.status_code, user_id=user_id)
            raise BackendError(resp.status_code, resp.text)
        return resp.json()["id"]

    # ------------------------------------------------------------------
    # Generations
    # ------------------------------------------------------------------

    async def create_generation(
        self,
        user_id: int,
        face_upload_id: str,
        archetype: str,
        n_images: int = 4,
    ) -> str:
        """user_id is internal users.id. Returns job uuid."""
        payload = {
            "user_id": user_id,
            "face_upload_id": face_upload_id,
            "archetype": archetype,
            "n_images": n_images,
        }
        resp = await _request_with_retry(
            self._client, "POST", "/v1/generations", json=payload
        )
        if resp.status_code >= 400:
            log.error("create_generation_failed", status=resp.status_code, user_id=user_id)
            raise BackendError(resp.status_code, resp.text)
        return resp.json()["id"]

    async def get_generation(self, job_id: str) -> dict[str, Any]:
        """Returns dict with keys: status, results (list of image URLs), error."""
        resp = await _request_with_retry(
            self._client, "GET", f"/v1/generations/{job_id}"
        )
        if resp.status_code >= 400:
            log.error("get_generation_failed", status=resp.status_code, job_id=job_id)
            raise BackendError(resp.status_code, resp.text)
        return resp.json()

    # ------------------------------------------------------------------
    # Payments
    # ------------------------------------------------------------------

    async def record_payment(
        self,
        user_id: int,
        telegram_payment_charge_id: str,
        amount_stars: int,
        package_id: str,
    ) -> dict[str, Any]:
        """
        Register a confirmed Stars payment in the backend ledger.
        Idempotent — safe to call multiple times with the same charge_id.
        Returns dict with keys: payment_id, granted_credits, new_balance.
        """
        payload = {
            "user_id": user_id,
            "telegram_payment_charge_id": telegram_payment_charge_id,
            "amount_stars": amount_stars,
            "package_id": package_id,
        }
        resp = await _request_with_retry(
            self._client, "POST", "/v1/payments/record", json=payload
        )
        if resp.status_code >= 400:
            log.error(
                "record_payment_failed",
                status=resp.status_code,
                telegram_payment_charge_id=telegram_payment_charge_id,
            )
            raise BackendError(resp.status_code, resp.text)
        return resp.json()

    async def get_quota(self, telegram_id: int) -> dict[str, Any]:
        """
        Returns dict with keys: user_id, generations_balance.
        Used by /balance command.
        """
        resp = await _request_with_retry(
            self._client,
            "GET",
            "/v1/users/me/quota",
            params={"telegram_id": telegram_id},
        )
        if resp.status_code >= 400:
            log.error("get_quota_failed", status=resp.status_code, telegram_id=telegram_id)
            raise BackendError(resp.status_code, resp.text)
        return resp.json()

    # ------------------------------------------------------------------
    # Bio generation
    # ------------------------------------------------------------------

    async def generate_bio(
        self,
        user_id: int,
        archetype: str,
        inputs: dict[str, Any],
    ) -> str:
        """Returns bio text string."""
        payload = {"user_id": user_id, "archetype": archetype, "inputs": inputs}
        resp = await _request_with_retry(
            self._client, "POST", "/v1/bio/generate", json=payload
        )
        if resp.status_code >= 400:
            log.error("generate_bio_failed", status=resp.status_code, user_id=user_id)
            raise BackendError(resp.status_code, resp.text)
        return resp.json()["text"]


class BackendError(Exception):
    def __init__(self, status: int, body: str) -> None:
        self.status = status
        self.body = body
        super().__init__(f"BackendError {status}: {body[:120]}")

    @property
    def is_client_error(self) -> bool:
        return 400 <= self.status < 500


# Module-level singleton — created once, reused across handlers
backend = BackendClient()
