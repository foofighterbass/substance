# Bot

Telegram-бот на aiogram 3. Главный пользовательский интерфейс продукта.

## Поток

```
/start
  └─ Inline-кнопка «Согласен на обработку биометрии» (ФЗ-152)
      └─ AwaitingFace: пришли video_note или photo
          └─ AwaitingArchetype: 5 inline-кнопок (студент/корпоративный/спортсмен/...)
              └─ AwaitingBioAge → Profession → Facts → Tone
                  └─ Generating: создаётся job в backend, ждём pubsub-уведомление
                      └─ Doneы: media_group из 4-6 фото + bio в отдельном сообщении
```

## Модули

```
src/bot/
├── main.py              # entry: dispatcher, polling/webhook, notify_listener task
├── config.py            # pydantic-settings из .env
├── backend_client.py    # httpx async-клиент к backend (X-Internal-Token)
├── notify_listener.py   # подписка на Redis bot:notify, доставка результатов
├── states.py            # FSM StatesGroup
├── i18n/ru.py           # все RU-строки в одном файле (готово к i18n v2)
├── handlers/
│   ├── start.py             # /start, /help, /cancel, consent callback
│   ├── face_upload.py       # video_note и photo
│   ├── archetype.py         # inline-кнопки
│   ├── bio_inputs.py        # 4 шага Q&A
│   ├── generation.py        # триггер create_generation + generate_bio
│   ├── delivery.py          # send_media_group + bio
│   ├── payments.py          # stub — заполнит payments-engineer
│   └── errors.py            # глобальный error handler
└── middleware/
    ├── logging.py       # structlog с telegram_id binding, БЕЗ имени/текста
    └── throttle.py      # Redis SETNX 1 генерация в 60 сек
```

## Локальный запуск (поллинг)

```bash
cp ../.env.example ../.env  # из корня репо
# заполни BOT_TOKEN, BACKEND_URL=http://localhost:8000, BACKEND_INTERNAL_TOKEN

cd bot
uv pip install --system -e ".[dev]"
PYTHONPATH=src python -m bot.main
```

В отдельных терминалах поднять backend (`uvicorn src.api.main:app`) и worker (`arq src.workers.main.WorkerSettings`).

## Production (webhook)

Установить в `.env`:
```
BOT_WEBHOOK_URL=https://yourdomain.tld/webhook
BOT_WEBHOOK_SECRET=<random-32-chars>
```

При запуске бот сам зарегистрирует webhook через `set_webhook` и поднимет aiohttp-сервер на `:8080/webhook`.

## Тесты

```bash
pytest -v
```

## Что НЕ делается на стороне бота

- НЕ ходим в image-gen API напрямую — только через backend.
- НЕ храним пользовательские лица локально — стримим сразу в backend.
- НЕ пишем в логи имена, username, тексты сообщений — только telegram_id.

## Контракт с backend

- Header: `X-Internal-Token: $BACKEND_INTERNAL_TOKEN` на все запросы.
- Эндпоинты: см. `backend/README.md`.
- Уведомления о готовых job — Redis pubsub `bot:notify`, payload JSON `{telegram_id, job_id, status}`.
