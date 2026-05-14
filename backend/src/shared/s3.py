import io
from contextlib import asynccontextmanager
from typing import Any

import aioboto3
from botocore.exceptions import ClientError

from src.shared.config import get_settings
from src.shared.logging import get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def _s3_client():
    settings = get_settings()
    session = aioboto3.Session(
        aws_access_key_id=settings.s3_access_key_id,
        aws_secret_access_key=settings.s3_secret_access_key,
        region_name=settings.s3_region,
    )
    async with session.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
    ) as client:
        yield client


async def upload_bytes(
    key: str,
    data: bytes,
    bucket: str | None = None,
    content_type: str = "application/octet-stream",
) -> str:
    settings = get_settings()
    bucket = bucket or settings.s3_bucket_uploads
    extra: dict[str, Any] = {"Bucket": bucket, "Key": key, "Body": data, "ContentType": content_type}
    if settings.s3_server_side_encryption:
        extra["ServerSideEncryption"] = settings.s3_server_side_encryption
    async with _s3_client() as client:
        await client.put_object(**extra)
    logger.info("s3.upload", bucket=bucket, size=len(data))
    return key


async def upload_fileobj(
    key: str,
    fileobj: io.IOBase,
    bucket: str | None = None,
    content_type: str = "application/octet-stream",
) -> str:
    settings = get_settings()
    bucket = bucket or settings.s3_bucket_uploads
    extra_args: dict[str, Any] = {"ContentType": content_type}
    if settings.s3_server_side_encryption:
        extra_args["ServerSideEncryption"] = settings.s3_server_side_encryption
    async with _s3_client() as client:
        await client.upload_fileobj(fileobj, bucket, key, ExtraArgs=extra_args)
    logger.info("s3.upload_fileobj", bucket=bucket)
    return key


async def download_bytes(key: str, bucket: str | None = None) -> bytes:
    settings = get_settings()
    bucket = bucket or settings.s3_bucket_uploads
    async with _s3_client() as client:
        response = await client.get_object(Bucket=bucket, Key=key)
        return await response["Body"].read()


async def delete_object(key: str, bucket: str | None = None) -> None:
    settings = get_settings()
    bucket = bucket or settings.s3_bucket_uploads
    async with _s3_client() as client:
        try:
            await client.delete_object(Bucket=bucket, Key=key)
            logger.info("s3.delete", bucket=bucket)
        except ClientError as exc:
            logger.warning("s3.delete_failed", bucket=bucket, error=str(exc))


async def generate_presigned_url(
    key: str,
    bucket: str | None = None,
    ttl: int | None = None,
    operation: str = "get_object",
) -> str:
    settings = get_settings()
    bucket = bucket or settings.s3_bucket_results
    ttl = ttl or settings.s3_presigned_url_ttl
    async with _s3_client() as client:
        url = await client.generate_presigned_url(
            operation,
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=ttl,
        )
    return url


async def ensure_buckets_exist() -> None:
    settings = get_settings()
    for bucket in (settings.s3_bucket_uploads, settings.s3_bucket_results):
        async with _s3_client() as client:
            try:
                await client.head_bucket(Bucket=bucket)
            except ClientError:
                await client.create_bucket(Bucket=bucket)
                logger.info("s3.bucket_created", bucket=bucket)
