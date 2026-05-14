# AI Dating Profile Booster

Telegram-бот для генерации привлекательных фото и описаний дейтинг-анкет на основе видеокружков/фото пользователя.

## Quick start (dev)

```bash
cp .env.example .env
# заполни BOT_TOKEN, FAL_API_KEY, REPLICATE_API_TOKEN
docker compose up -d postgres redis minio
docker compose up backend bot
```

## Структура

- [bot/](bot/) — Telegram-бот на aiogram 3.x
- [backend/](backend/) — FastAPI + ARQ workers + Postgres
- [admin/](admin/) — админ-панель на Next.js
- [docs/](docs/) — исследования, промпт-инженерия, копирайтинг
- [infra/](infra/) — docker-compose, CI, мониторинг

См. [AGENTS.md](AGENTS.md) — общие конвенции, стек, контракты между сервисами.
См. [CLAUDE.md](CLAUDE.md) — продуктовое видение и принципы.

## MVP scope

1. Bot: загрузка video_note → генерация 4-6 фото → отправка.
2. Backend: оркестрация, S3, провайдер.
3. Платежи: Telegram Stars, тариф «пакет генераций».
4. Admin: минимальная (пользователи, генерации, выручка).
5. Image-gen: fal.ai vs Replicate сравнение → выбор по результатам.
