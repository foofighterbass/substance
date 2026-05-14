# Backend

FastAPI + Postgres + Redis + ARQ + S3. Один процесс API и один-два ARQ-воркера в проде.

## Структура

```
src/
├── api/
│   ├── main.py            # FastAPI приложение
│   ├── deps.py            # auth deps (X-Internal-Token, JWT)
│   ├── security.py        # bcrypt + JWT
│   ├── schemas.py         # Pydantic-схемы запросов/ответов
│   └── routers/
│       ├── health.py
│       ├── users.py            # POST /v1/users/upsert
│       ├── uploads.py          # POST /v1/uploads/face
│       ├── generations.py      # POST /v1/generations, GET /v1/generations/{id}
│       ├── bio.py              # POST /v1/bio/generate (stub)
│       ├── admin_auth.py       # POST /admin/auth/login
│       ├── admin_users.py
│       ├── admin_generations.py
│       └── admin_stats.py
├── workers/
│   ├── main.py            # WorkerSettings для ARQ
│   └── tasks.py           # generate_images_task, cleanup_expired_faces_task
├── integrations/
│   └── image_gen/         # ImageGenProvider + fal/replicate adapters
└── shared/
    ├── config.py          # pydantic-settings из .env
    ├── db.py              # async engine, session dep
    ├── s3.py              # aioboto3 wrapper
    ├── redis_client.py    # pubsub publisher
    ├── logging.py         # structlog JSON
    └── models/            # SQLAlchemy models
```

## Локальный запуск

```bash
# Из корня репо
cp .env.example .env  # заполни секреты
docker compose up -d postgres redis minio

cd backend
uv pip install --system -e ".[dev]"
alembic upgrade head
uvicorn src.api.main:app --reload --port 8000
```

В отдельном терминале — воркер:
```bash
arq src.workers.main.WorkerSettings
```

## Миграции

```bash
alembic revision --autogenerate -m "..."
alembic upgrade head
alembic downgrade -1
```

## Тесты

```bash
pytest -v
```

Unit-тесты не требуют Postgres/Redis. Интеграционные тесты с testcontainers — отдельным PR из qa-test-engineer.

## Создать первого админа (вручную через psql)

```sql
-- сгенерировать hash отдельно:
-- python -c "from src.api.security import hash_password; print(hash_password('your-password'))"
INSERT INTO admin_users (email, password_hash)
VALUES ('foofighterbass@gmail.com', '$2b$12$...');
```

## Контракты с другими сервисами

- **Bot → backend**: HTTP с header `X-Internal-Token: $BACKEND_INTERNAL_TOKEN`.
- **Backend → bot**: Redis pubsub channel `bot:notify`, payload `"{user_id}:{job_id}"`.
- **Admin → backend**: `Authorization: Bearer $JWT` на `/admin/*`.

## Биометрия (ФЗ-152)

- `face_uploads.expires_at` = received_at + `FACE_UPLOAD_TTL_SECONDS` (по умолчанию 1 час).
- После успешной генерации задача `generate_images_task` сразу удаляет S3-объект и проставляет `deleted_at`.
- Cron `cleanup_expired_faces_task` подбирает то, что не было удалено явно.
- `POST /v1/users/upsert` принимает `consent_biometric=true` — без этого `upload_face` и `create_generation` отдают 403.
