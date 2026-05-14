# QA — Test Infrastructure Guide

## pytest Markers

| Marker | Meaning | Docker needed |
|---|---|---|
| `integration` | Tests that use real Postgres / Redis / MinIO via testcontainers | Yes |
| `slow` | Long-running tests (> 30 s) | Depends |
| _(no marker)_ | Pure unit tests — no external services | No |

## Running Unit Tests (fast, no Docker)

```bash
# Backend
cd backend
pytest -m "not integration" -v

# Bot
cd bot
pytest -m "not integration" -v
```

These run in < 30 seconds and require only installed Python packages.

## Running Integration Tests (Docker required)

Docker must be running. testcontainers pulls Postgres 16, Redis 7, and MinIO images automatically.

```bash
# Backend integration (Postgres + Redis + MinIO)
cd backend
pip install boto3  # extra dep for bucket creation
pytest -m integration -v

# Bot integration (MemoryStorage + respx mocks)
cd bot
pytest -m integration -v
```

First run pulls container images (~1–2 minutes). Subsequent runs reuse cached images and take ~30–60 seconds.

### Running everything

```bash
# From repo root
cd backend && pytest && cd ../bot && pytest
```

## Running E2E Tests on Staging

E2E tests are manual. Follow the checklist in `docs/qa/e2e-test-plan.md`.

Requirements:
- A staging bot token (never use production token)
- Telegram account for testing
- Stars sandbox credentials
- Access to staging backend and Sentry

## File Locations

| File | Purpose |
|---|---|
| `backend/tests/conftest.py` | Unit test fixtures (no DB) |
| `backend/tests/integration/conftest.py` | testcontainers setup, alembic migrations, session teardown |
| `backend/tests/integration/factories.py` | ORM object factories for test data |
| `bot/tests/integration/conftest.py` | MemoryStorage, mock_bot, respx backend mock |
| `docs/qa/e2e-test-plan.md` | Manual E2E scenarios + pre-release checklist |
| `.github/workflows/ci.yml` | CI pipeline (lint + unit + integration + docker build) |

## CI Pipeline Summary

On every PR and push to `main`:

1. `lint-backend` — ruff check + format on backend
2. `lint-bot` — ruff check + format on bot
3. `lint-admin` — ESLint on admin (skipped if directory absent)
4. `test-backend-unit` — fast, no Docker
5. `test-bot-unit` — fast, no Docker
6. `test-backend-integration` — testcontainers, ~60 s
7. `test-bot-integration` — MemoryStorage + respx, ~10 s
8. `test-admin` — npm build (skipped if absent)
9. `build-docker` — `docker compose build --parallel` smoke

Integration tests run after unit tests pass (fail-fast on lint/unit errors).
