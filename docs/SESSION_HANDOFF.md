# Session Handoff — 2026-05-14

> Сохранено в конце сессии. Цель: следующий запуск Claude Code (или другая команда) подхватывает проект без потери контекста.

## Что было сделано в этой сессии

С пустого репо (был только CLAUDE.md) → тонкий MVP-скелет через 9 ролей-агентов в 3 волны:

1. **Wave 1** — research + копирайтинг + image-gen план + backend + bot scaffold (5 агентов параллельно). Часть агентов упёрлась в лимиты, оборванные хвосты дописаны inline.
2. **Wave 2** — admin-panel (Next.js 15) + payments (Telegram Stars). 2 inline security-фикса.
3. **Wave 3** — qa-test-engineer (45 integration-тестов + E2E план + CI) + privacy-security-reviewer (ФЗ-152 чек-лист, 2 из 5 блокеров закрыты inline).

Итого 151 файл. См. [README.md](../README.md) для обзора, [AGENTS.md](../AGENTS.md) для конвенций.

## Решения, зафиксированные с пользователем

- MVP scope: **тонкий MVP** (bot + 1 image-gen + админка + Stars).
- Image-gen: **fal.ai vs Replicate сравниваем на тесте** перед выбором (сейчас оба stub).
- Язык: **RU-only**, строки в [bot/src/bot/i18n/ru.py](../bot/src/bot/i18n/ru.py).
- Платежи: **только Telegram Stars** (YooKassa отложен).

## Что работает прямо сейчас

```bash
cp .env.example .env  # BOT_TOKEN минимум
docker compose up -d
docker compose logs -f bot worker
```

Бот: /start → consent (ФЗ-152) → photo/video_note → archetype → 4-step bio Q&A → backend job → 4 stub-картинки + bio.
Платежи: /buy → 3 пакета Stars → pre_checkout → successful_payment → запись в ledger → инкремент квоты.
/balance показывает остаток.

## Что осталось до публичного запуска

### Блокеры ФЗ-152 (открыты)

| # | Что | Где фиксить | Объём |
|---|---|---|---|
| 1 | `/delete_me` endpoint + бот команда. **Анонимизация**, не DELETE (FK RESTRICT на payments). | new route in [backend/src/api/routers/users.py](../backend/src/api/routers/users.py) + new handler in [bot/src/bot/handlers/](../bot/src/bot/handlers/) | ~4ч |
| 2 | Полный текст согласия по ст. 9 ч. 4 (оператор, цели, обработчик fal.ai в США, срок, отзыв, контакты) | [bot/src/bot/i18n/ru.py](../bot/src/bot/i18n/ru.py) `start_welcome` | ~2ч + юр.ревью |
| 3 | РКН форма Р20001 | pd.rkn.gov.ru | ~30 дней рассмотрение |

См. полный аудит: [docs/privacy/security-review.md](privacy/security-review.md).

### Закрыто inline в этой сессии

- ✅ S3 SSE (`AES256` в [backend/src/shared/s3.py](../backend/src/shared/s3.py))
- ✅ Rate-limit на `/admin/auth/login` (5/мин per IP+email, Redis-based)
- ✅ Amount-tampering check в `record_payment` (amount_stars vs PACKAGES)
- ✅ Fallback `upsert_user` в `successful_payment` (deep-link to invoice case)
- ✅ S3-пути `faces/{user_id}/...` убраны из логов
- ✅ Прод-чек-лист в [infra/README.md](../infra/README.md)

### Реальная интеграция fal.ai

Сейчас [backend/src/integrations/image_gen/fal.py](../backend/src/integrations/image_gen/fal.py) — stub (отдаёт placeholder JPEG при пустом FAL_API_KEY). Чтобы снять stub:
1. Запустить сравнение по [docs/image-gen/provider-comparison.md](image-gen/provider-comparison.md) — 8-10 лиц × 5 стилей × fal/Replicate.
2. Выбрать модель (рекомендация в [docs/image-gen/README.md](image-gen/README.md): fal.ai PuLID-FLUX primary).
3. Реализовать клиент по [docs/image-gen/integration-spec.md](image-gen/integration-spec.md).

## Архитектура (кратко для будущей сессии)

```
bot (aiogram 3) ──X-Internal-Token──> backend (FastAPI) ──> Postgres + Redis + S3
                                            │
                                            ├──> ARQ worker ──> image-gen provider (stub)
                                            │                  └──> деление face после генерации
                                            │
                                            └──> Redis pubsub "bot:notify" {telegram_id, job_id, status}
                                                       ↑
admin (Next.js 15) ──JWT in httpOnly cookie──> backend  │
                                                       │
бот listens ────────────────────────────────────────────┘
```

Контракт зафиксирован в [AGENTS.md](../AGENTS.md). Никаких прямых вызовов image-gen из бота, никаких прямых SQL из админки.

## Где смотреть когда подхватываешь

1. [README.md](../README.md) — обзор.
2. [AGENTS.md](../AGENTS.md) — конвенции, стек, контракты.
3. [docs/privacy/security-review.md](privacy/security-review.md) — что осталось до запуска.
4. [docs/qa/e2e-test-plan.md](qa/e2e-test-plan.md) — ручной QA чек-лист.
5. Этот файл.

## Известные тонкие места

- `_mark_failed` в [backend/src/workers/tasks.py](../backend/src/workers/tasks.py) НЕ удаляет лицо синхронно — ждёт cron (макс 1ч15мин). Рекомендуется добавить `_delete_face_upload` в error paths.
- `username`/`first_name` хранятся в `users` вечно и используются для ILIKE в админ-поиске — текущий consent их не покрывает.
- `ondelete="RESTRICT"` на `payments.user_id` → физическое удаление user'а невозможно → `/delete_me` обязан делать анонимизацию.
- Sentry упомянут везде, но SDK не подключён. Если включать — обязательно `before_send`-scrub username/first_name/S3-paths.
- Реальная интеграция fal.ai не сделана — все генерации возвращают placeholder JPEG.

## Что НЕ нужно делать (без явного решения)

- Не разворачивать в prod без закрытия 3-х блокеров ФЗ-152.
- Не использовать MinIO с дефолтными creds в prod (предупреждение в [infra/README.md](../infra/README.md)).
- Не добавлять YooKassa / Stripe — нарушение правил Telegram для digital goods.
- Не хранить раш-байты лица дольше 1 часа (`FACE_UPLOAD_TTL_SECONDS`).
