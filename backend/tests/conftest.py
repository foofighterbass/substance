import os
from collections.abc import AsyncGenerator

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("BACKEND_INTERNAL_TOKEN", "test-internal-token")
os.environ.setdefault("ADMIN_JWT_SECRET", "test-jwt-secret-please-rotate")
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://app:app@localhost:5432/app_test")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/9")
os.environ.setdefault("S3_ENDPOINT_URL", "http://localhost:9000")
os.environ.setdefault("S3_ACCESS_KEY_ID", "minioadmin")
os.environ.setdefault("S3_SECRET_ACCESS_KEY", "minioadmin")
os.environ.setdefault("S3_BUCKET_UPLOADS", "uploads")
os.environ.setdefault("S3_BUCKET_RESULTS", "results")


@pytest.fixture
def client() -> TestClient:
    from src.api.main import create_app

    return TestClient(create_app())


@pytest.fixture
def internal_headers() -> dict[str, str]:
    return {"X-Internal-Token": os.environ["BACKEND_INTERNAL_TOKEN"]}
