"""
Integration test fixtures.

Containers (scope=session): Postgres, Redis, MinIO.
Alembic migrations run once per session.
Table truncation runs between every test (scope=function).

Usage:
    pytest -m integration            # run only integration tests
    pytest -m "not integration"      # skip integration tests (fast, no Docker needed)
"""

from __future__ import annotations

import os
import subprocess
import time
from typing import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from testcontainers.core.container import DockerContainer
from testcontainers.core.waiting_utils import wait_for_logs
from testcontainers.postgres import PostgresContainer
from testcontainers.redis import RedisContainer

# ---------------------------------------------------------------------------
# pytest markers
# ---------------------------------------------------------------------------

pytest_markers = [
    "integration: marks tests as integration tests (require Docker)",
    "slow: marks tests as slow-running",
]


def pytest_configure(config):
    config.addinivalue_line("markers", "integration: requires Docker — Postgres, Redis, MinIO")
    config.addinivalue_line("markers", "slow: slow-running test")


# ---------------------------------------------------------------------------
# Postgres container + Alembic migrations  (session scope)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def pg_container() -> Generator[PostgresContainer, None, None]:
    container = PostgresContainer(
        image="postgres:16-alpine",
        username="app",
        password="app",
        dbname="app_test",
    )
    with container:
        yield container


@pytest.fixture(scope="session")
def pg_url(pg_container: PostgresContainer) -> str:
    """Return asyncpg DSN for the test Postgres instance."""
    host = pg_container.get_container_host_ip()
    port = pg_container.get_exposed_port(5432)
    return f"postgresql+asyncpg://app:app@{host}:{port}/app_test"


@pytest.fixture(scope="session")
def pg_sync_url(pg_container: PostgresContainer) -> str:
    """Return plain psycopg2-style DSN for Alembic (sync)."""
    host = pg_container.get_container_host_ip()
    port = pg_container.get_exposed_port(5432)
    return f"postgresql://app:app@{host}:{port}/app_test"


@pytest.fixture(scope="session", autouse=True)
def run_alembic_migrations(pg_sync_url: str, pg_url: str) -> None:
    """Run alembic upgrade head once for the entire test session."""
    env = {**os.environ, "DATABASE_URL": pg_url}
    # Run from the backend directory so alembic.ini is found
    backend_dir = os.path.join(os.path.dirname(__file__), "..", "..")
    result = subprocess.run(
        ["alembic", "upgrade", "head"],
        cwd=backend_dir,
        capture_output=True,
        text=True,
        env=env,
    )
    if result.returncode != 0:
        raise RuntimeError(f"alembic upgrade head failed:\n{result.stderr}")


# ---------------------------------------------------------------------------
# Redis container  (session scope)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def redis_container() -> Generator[RedisContainer, None, None]:
    container = RedisContainer(image="redis:7-alpine")
    with container:
        yield container


@pytest.fixture(scope="session")
def redis_url(redis_container: RedisContainer) -> str:
    host = redis_container.get_container_host_ip()
    port = redis_container.get_exposed_port(6379)
    return f"redis://{host}:{port}/0"


# ---------------------------------------------------------------------------
# MinIO container  (session scope)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def minio_container() -> Generator[DockerContainer, None, None]:
    container = (
        DockerContainer("minio/minio:latest")
        .with_command("server /data --console-address :9001")
        .with_env("MINIO_ROOT_USER", "minioadmin")
        .with_env("MINIO_ROOT_PASSWORD", "minioadmin")
        .with_exposed_ports(9000)
    )
    with container:
        # Wait for MinIO to be ready
        wait_for_logs(container, "API:", timeout=30)
        yield container


@pytest.fixture(scope="session")
def minio_endpoint(minio_container: DockerContainer) -> str:
    host = minio_container.get_container_host_ip()
    port = minio_container.get_exposed_port(9000)
    return f"http://{host}:{port}"


@pytest.fixture(scope="session", autouse=True)
def create_minio_buckets(minio_endpoint: str) -> None:
    """Create required buckets in MinIO using boto3 (sync, once per session)."""
    import boto3
    from botocore.config import Config

    client = boto3.client(
        "s3",
        endpoint_url=minio_endpoint,
        aws_access_key_id="minioadmin",
        aws_secret_access_key="minioadmin",
        region_name="us-east-1",
        config=Config(signature_version="s3v4"),
    )
    for bucket in ("uploads", "results"):
        try:
            client.head_bucket(Bucket=bucket)
        except Exception:
            client.create_bucket(Bucket=bucket)


# ---------------------------------------------------------------------------
# SQLAlchemy async engine + session  (session scope engine, function scope session)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def async_engine(pg_url: str, run_alembic_migrations):
    engine = create_async_engine(pg_url, future=True, echo=False)
    yield engine
    # Synchronous teardown: schedule dispose via event loop
    import asyncio

    asyncio.get_event_loop().run_until_complete(engine.dispose())


@pytest_asyncio.fixture(scope="function")
async def db_session(async_engine) -> AsyncGenerator[AsyncSession, None]:
    """
    Yields a transactional session that is rolled back after each test.
    This is cheaper than TRUNCATE for most tests.
    """
    connection = await async_engine.connect()
    transaction = await connection.begin()
    session_factory = async_sessionmaker(bind=connection, expire_on_commit=False, autoflush=False)
    session = session_factory()
    try:
        yield session
    finally:
        await session.close()
        await transaction.rollback()
        await connection.close()


# ---------------------------------------------------------------------------
# Env-vars override + FastAPI test client  (function scope)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def app_env(pg_url: str, redis_url: str, minio_endpoint: str, monkeypatch):
    """Override env vars so get_settings() sees test containers."""
    monkeypatch.setenv("DATABASE_URL", pg_url)
    monkeypatch.setenv("REDIS_URL", redis_url)
    monkeypatch.setenv("S3_ENDPOINT_URL", minio_endpoint)
    monkeypatch.setenv("S3_ACCESS_KEY_ID", "minioadmin")
    monkeypatch.setenv("S3_SECRET_ACCESS_KEY", "minioadmin")
    monkeypatch.setenv("S3_BUCKET_UPLOADS", "uploads")
    monkeypatch.setenv("S3_BUCKET_RESULTS", "results")
    monkeypatch.setenv("BACKEND_INTERNAL_TOKEN", "test-internal-token")
    monkeypatch.setenv("ADMIN_JWT_SECRET", "test-jwt-secret-please-rotate")

    # Clear lru_cache so settings are re-read from monkeypatched env
    from src.shared import config as cfg_module
    from src.shared import db as db_module
    from src.shared import redis_client as redis_module
    from src.shared import s3 as s3_module
    from src.integrations.image_gen import factory as factory_module

    cfg_module.get_settings.cache_clear()
    db_module._engine = None
    db_module._sessionmaker = None
    redis_module.get_redis.cache_clear()
    factory_module.get_image_gen_provider.cache_clear()


@pytest_asyncio.fixture(scope="function")
async def async_client(app_env) -> AsyncGenerator[AsyncClient, None]:
    """Async HTTPX client wired to the FastAPI app via ASGI transport."""
    from src.api.main import create_app

    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


# ---------------------------------------------------------------------------
# Common auth headers
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def internal_headers() -> dict[str, str]:
    return {"X-Internal-Token": "test-internal-token"}
