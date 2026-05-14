# Infra

## Locаl dev стэк

```bash
cp .env.example .env  # из корня репо
# заполни BOT_TOKEN минимум; FAL_API_KEY можно оставить пустым для stub-режима
docker compose up -d
docker compose logs -f bot worker
```

Сервисы:
| Сервис    | Порт         | Назначение                                  |
|-----------|--------------|---------------------------------------------|
| postgres  | 5432         | Главная БД                                  |
| redis     | 6379         | FSM-storage, ARQ queue, pubsub `bot:notify` |
| minio     | 9000 / 9001  | S3 / web console (admin/admin)              |
| backend   | 8000         | FastAPI (`/healthz`, `/v1/*`, `/admin/*`)   |
| worker    | —            | ARQ воркер                                  |
| bot       | —            | Telegram бот (polling-режим)                |

## Миграции

Запускаются автоматически контейнером `backend-migrate` перед `backend`. Вручную:

```bash
docker compose run --rm backend-migrate alembic upgrade head
docker compose run --rm backend-migrate alembic revision --autogenerate -m "..."
```

## Создание первого админа

```bash
docker compose exec postgres psql -U app -d app
```
```sql
-- сначала сгенерируй hash:
-- docker compose exec backend python -c "from src.api.security import hash_password; print(hash_password('your-pw'))"
INSERT INTO admin_users (email, password_hash) VALUES ('foofighterbass@gmail.com', '...');
```

## ⚠️ Перед prod-деплоем (блокеры из [security-review](../docs/privacy/security-review.md))

- [ ] **MinIO заменить на managed S3** (Selectel/Yandex). Дефолтные creds `minioadmin/minioadmin` — только dev.
- [ ] Сильные секреты в `.env`: `BACKEND_INTERNAL_TOKEN` ≥ 32 байт, `ADMIN_JWT_SECRET` ≥ 32 байт.
- [ ] Bucket-level default encryption на `uploads` и `results` (SSE-S3 минимум, SSE-KMS лучше).
- [ ] S3 lifecycle policy на `uploads`: `Expiration: 1 day` — страховка от файлов-сирот.
- [ ] Подать в РКН форму Р20001 ДО публичного запуска (~30 дней).
- [ ] Endpoint `/v1/users/{telegram_id}/forget` + бот команда `/delete_me` (ст. 14 ФЗ-152) — сейчас не реализованы.
- [ ] Полный текст согласия в боте (ст. 9 ч. 4 ФЗ-152) — сейчас декоративный.
- [ ] TLS на reverse-proxy перед backend.
- [ ] Закрыть порты 5432/6379/9000/8000 firewall'ом, наружу только 443.
- [ ] Sentry с `before_send`-scrub: drop username/first_name/S3-paths/Authorization headers.

## Production deployment (будущее)

- VPS (Selectel/Hetzner) + managed Postgres + S3
- HTTPS через Caddy/Nginx + Let's Encrypt
- `BOT_WEBHOOK_URL=https://yourdomain.tld/webhook` в `.env`
- GitHub Actions: build → push в GHCR → ssh deploy

CI/CD пайплайн добавит devops-engineer следующей итерацией.
