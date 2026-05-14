# AI Dating Profile Booster

Telegram-бот, который по фотографиям/видеокружкам пользователя генерирует привлекательные фото для дейтинг-приложений и составляет «человечные» описания анкет. Сопровождается админ-панелью (конфиги внешних сервисов, пользователи, финстатистика).

## Архитектура (planned)

- **Bot**: Python + aiogram 3.x. Принимает video_note / photo, валидирует, ставит задачу в очередь.
- **Backend API**: FastAPI + SQLAlchemy async + Postgres + Redis.
- **Workers**: ARQ (или Celery) — обращаются к внешним image-gen API.
- **Image generation**: внешние провайдеры (fal.ai / Replicate) — InstantID / PhotoMaker / FLUX-based face-preserving.
- **Storage**: S3-compatible (MinIO в dev, managed в prod).
- **Admin panel**: Next.js 15 + shadcn/ui + TanStack.
- **Payments**: Telegram Stars (digital goods обязателен), YooKassa для физ. услуг.

Структура папок появится по мере разработки. Сейчас репо пустой.

## Какого агента когда вызывать

Используй subagent через `Agent(subagent_type="...", ...)` или просто упомяни роль — Claude подхватит сам.

| Задача | Агент |
|---|---|
| Что-либо в боте: handlers, FSM, video_note, webhooks | `telegram-bot-engineer` |
| Выбор / интеграция нейросетей для генерации фото, prompt engineering | `ai-image-engineer` |
| Бэкенд: API, БД, очереди, S3, миграции | `backend-engineer` |
| Админ-панель: дашборды, таблицы, формы | `admin-panel-dev` |
| Оплаты: Stars, подписки, рефанды, реконсиляция | `payments-engineer` |
| Деплой, Docker, CI, мониторинг | `devops-engineer` |
| Социсследование, разбор конкурентов, рубрика «привлекательной анкеты» | `market-researcher` |
| Написание био, человечных описаний, промптов под платформы | `profile-copywriter` |
| Тесты (unit/integration/E2E), мокирование внешних API | `qa-test-engineer` |
| Обзор PR на предмет приватности/безопасности (биометрия, ФЗ-152, GDPR) | `privacy-security-reviewer` |

## Скиллы

Вызываются через `/<имя-скилла>`:

- `/analyze-dating-profile` — оценить анкету (фото + текст), получить ранжированный список фиксов
- `/generate-image-prompt` — построить prompt для face-preserving генерации
- `/compare-image-models` — сравнить модели по цене/качеству/идентичности
- `/tg-bot-flow-test` — E2E чек-лист для проверки бота перед релизом

## Принципы по продукту

- **Идентичность лица > стилистика.** Фото, не похожее на пользователя — бесполезно.
- **«Человечность» текста — конкурентное преимущество.** Все LLM-bio детектируются → специальные приёмы в `profile-copywriter`.
- **Платежи: Telegram Stars обязательны для digital goods** на iOS/Android. ~32% эффективная комиссия — закладывать в unit-economics.
- **Биометрия = особая категория ПД.** Согласие явное, retention ограниченный, право на удаление работает по-настоящему.

## Что ещё не решено

Эти решения откладываются до получения детального ТЗ:
- Конкретный image-gen провайдер (fal.ai vs Replicate)
- Стек админ-панели (Next.js custom vs Refine)
- Self-hosted GPU vs only external API
- RU-only или мультиязычно с самого старта
