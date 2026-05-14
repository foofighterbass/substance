# Конвенции для всех агентов

Этот файл — общий контракт между подагентами. Каждый агент ОБЯЗАН прочитать его перед работой.

## Структура репозитория (монорепо)

```
/Users/gladiator/Workdir/DEV/
├── CLAUDE.md                 # продуктовая декларация (read-only для агентов)
├── AGENTS.md                 # этот файл
├── README.md                 # обзор проекта
├── docker-compose.yml        # все сервисы локально
├── .env.example              # шаблон переменных окружения
├── bot/                      # telegram-bot-engineer
│   ├── pyproject.toml
│   ├── src/bot/
│   ├── tests/
│   └── Dockerfile
├── backend/                  # backend-engineer
│   ├── pyproject.toml
│   ├── alembic/
│   ├── src/
│   │   ├── api/              # FastAPI routes
│   │   ├── workers/          # ARQ tasks
│   │   ├── shared/           # модели, db, config, schemas
│   │   └── integrations/     # fal.ai / Replicate клиенты
│   ├── tests/
│   └── Dockerfile
├── admin/                    # admin-panel-dev (Next.js 15)
├── docs/
│   ├── research/             # market-researcher
│   ├── image-gen/            # ai-image-engineer
│   └── copywriting/          # profile-copywriter
└── infra/                    # devops-engineer
```

## Технологический стек (фиксированные версии)

| Слой           | Стек                                                          |
|----------------|---------------------------------------------------------------|
| Python         | 3.12                                                          |
| Менеджер пакетов | uv (быстрее poetry/pip)                                     |
| Bot            | aiogram 3.13+                                                 |
| Backend        | FastAPI 0.115+, Pydantic v2, SQLAlchemy 2.0 async             |
| DB             | PostgreSQL 16                                                 |
| Кеш/очередь    | Redis 7                                                       |
| Воркеры        | ARQ 0.26+                                                     |
| Storage        | MinIO (dev), S3-совместимое (prod)                            |
| Image-gen      | fal.ai как primary, Replicate как fallback (MVP сравнивает)   |
| Admin          | Next.js 15, shadcn/ui, TanStack Query, TanStack Table         |
| Payments       | Telegram Stars (только)                                       |

## Общие правила

1. **Один источник правды по схеме данных** — `backend/src/shared/models/`. Бот импортирует Pydantic-схемы оттуда (через wheel или editable install), не дублирует.
2. **Никакого хранения сырых лиц дольше срока обработки.** Биометрические артефакты удаляются по завершении генерации (см. `privacy-security-reviewer` правила).
3. **Все ключи через env.** Никаких хардкодов API-токенов даже в тестах.
4. **Логи без PII.** user_id (Telegram) — ок, имена/телефоны — нет.
5. **Идемпотентность платежей** — обязательна. Stars-чек по `telegram_payment_charge_id`.
6. **i18n** — RU-only сейчас, но строки выносить в `i18n/ru.toml`-стиле, чтобы потом не переписывать.
7. **Не создавать README в каждом подкаталоге** без явной нужды. Документация — в `docs/`.

## Контракт между бот ↔ backend

- Бот **НЕ** ходит напрямую в image-gen API. Он только:
  1. Получает video_note/photo → скачивает в S3
  2. Дёргает `POST /generations` в backend → получает `generation_id`
  3. Поллит `GET /generations/{id}` или слушает webhook от backend через Redis pubsub
- Backend оркестрирует: валидация → S3 upload → ARQ task → провайдер → результат → уведомление бота.

## Контракт между backend ↔ admin

- Admin использует только REST API из backend под `/admin/*` с отдельной auth (NextAuth + JWT, не Telegram).
- Никакого прямого SQL из admin.

## Шаги перед коммитом любого агента

1. `ruff check` и `ruff format` (Python) / `npm run lint` (TS).
2. Хотя бы один smoke-тест в `tests/`.
3. Обновить `docker-compose.yml` если добавляется сервис.
4. Обновить `.env.example` если добавляется секрет.

## Идемпотентность платежей

- Платежи — append-only ledger. Строки в таблице `payments` только добавляются, никогда не обновляются (кроме поля `status` при рефанде).
- `telegram_payment_charge_id` имеет UNIQUE constraint — это идемпотентный ключ.
- `POST /v1/payments/record` идемпотентен: повторный вызов с тем же `telegram_payment_charge_id` возвращает 200 с существующим `payment_id` и текущим балансом, кредиты повторно не начисляются.
- Рефанд не удаляет строку платежа — добавляет отдельную запись через поле `status = "refunded"`, баланс уменьшается атомарно через `SELECT FOR UPDATE`.
- Квота списывается в `POST /v1/generations` атомарно через `SELECT FOR UPDATE` на `user_quota`. При нулевом балансе возвращается 402.
- Никогда не использовать user-provided ID как ключ идемпотентности — только provider-generated `telegram_payment_charge_id`.

## Биометрия и приватность (ФЗ-152)

- Полный аудит: [docs/privacy/security-review.md](docs/privacy/security-review.md).
- **Все объекты в S3-бакете `uploads` обязательно с `ServerSideEncryption=AES256`** ([s3.py](backend/src/shared/s3.py) уже это делает в `upload_bytes` / `upload_fileobj`).
- **MinIO с дефолтными creds `minioadmin/minioadmin` — ТОЛЬКО dev.** В prod заменить на managed S3 с сильным секретом, в `infra/` зафиксировать.
- Согласие на биометрию даётся ОТДЕЛЬНО, текст должен соответствовать ст. 9 ч. 4 ФЗ-152 (см. блокер #2 в security-review.md).
- Удаление по запросу пользователя обязательно (ст. 14). Из-за `ondelete="RESTRICT"` на `payments.user_id` — это **анонимизация** (обнуление username/first_name, проставление `deleted_at`), а не физический `DELETE FROM users`.
- Трансграничная передача в fal.ai (США) должна быть явно оформлена в consent + проверены ToS провайдера на «no-training-on-inputs».
- Логи: telegram_id ОК, hash(file_key) ОК, S3-пути с `faces/` — НЕТ, username/first_name/message text — НЕТ.

## Что НЕ делать

- Не добавлять mocks для БД в integration-тестах — поднимать реальный Postgres в Docker.
- Не вытаскивать секреты в репозиторий, даже временные.
- Не делать `git commit` без явного запроса пользователя.
- Не писать комментарии в коде без необходимости (см. CLAUDE.md гайд).
