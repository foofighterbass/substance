# Техническое решение: AI Dating Profile Booster

> **Формат:** анализ структурирован по ролям. Каждая секция — это то, что выдал бы соответствующий агент. После рестарта сессии можно будет вызвать любого агента отдельно для углубления.

---

## 0. Executive Summary

**Продукт.** Telegram-бот, который по 1-3 фото или video_note пользователя генерирует 5 «дейтинг-готовых» фотографий с сохранением идентичности лица + 3 варианта био, неотличимых от написанных людьми. Монетизация — Telegram Stars (кредиты + опциональная подписка).

**MVP-скоп (8-10 недель работы небольшой команды):**
- Telegram-бот на aiogram 3.x (онбординг, согласие, загрузка, выбор стилей, доставка)
- FastAPI бэкенд + Postgres + Redis + ARQ воркер
- Интеграция с **fal.ai** (PuLID-FLUX как основной, InstantID как fallback)
- Telegram Stars (кредитная модель: 50 Stars = 1 генерация, набор из 5 фото)
- Минимальная админ-панель на Next.js (дашборд, юзеры, финансы, конфиг)
- Конструктор био на основе собранной библиотеки шаблонов + LLM (GPT-4o-mini или Claude Haiku)

**Не-MVP (откладываем):** мультиязычность, A/B пулы промптов, веб-приложение, реферальная механика, расширенная аналитика, self-hosted GPU.

**Критические риски:** (1) комиссия Telegram Stars ~32% на iOS/Android режет маржу; (2) ФЗ-152 — биометрия, нужно явное согласие + правильный TTL; (3) провайдеры image-gen могут изменить ToS / повысить цены; (4) детектируемость AI-текста.

---

## 1. Market Researcher: рынок и продуктовое позиционирование

### Размер рынка
- **RU**: дейтинг-аудитория мужчин 22-40 ≈ 8-12 млн активных. Платящих за boost-сервисы — единицы процентов, реалистичный addressable: 100-300k.
- **EN**: ~150 млн активных мужчин на Tinder/Bumble/Hinge. AI-tools market ($PMF проверен RIZZ — $50M+ ARR за <2 года).

### Конкуренты
| Продукт | Что делает | Цена | Гэп |
|---|---|---|---|
| **RIZZ** (US) | AI-чат-помощник для переписки в скриншотах | $7-20/мес | Не генерит фото; нет RU |
| **YourMove.ai** (US) | Bio + opener + photo critique | $9-30/мес | Не генерит новые фото |
| **PhotoAI** (Pieter Levels) | Генерация фото в стилях | $39 разово | Нет TG-канала, нет био-помощи, нет RU |
| **Joi AI** (TG) | AI-girlfriend в TG | Stars подписка | Другой сегмент (companion, не booster) |
| **RU аналоги** | Практически отсутствуют как продукт; есть фрилансеры-фотографы | — | **Окно для нас** |

**Наш гэп:** RU-first, в Telegram (низкий friction), full-stack (фото + био), подписка через Stars.

### Что делает анкету привлекательной (рабочая модель)
По мета-анализу публичных исследований дейтинга + разбору профилей RIZZ/YourMove:

**Фото (вес ~70% решения):**
1. Первое фото — чёткое лицо, естественная улыбка, eye contact, без очков/шапки
2. Минимум 4 фото, разнообразие: outdoor + activity/hobby + social context
3. Свет: естественный (golden hour, окно) > студийный
4. Никаких bathroom selfies, групповых фото, где не понять кто ты, фото с детьми/животными в первом слоте

**Био (~30%):**
1. Конкретность > общие фразы («варю отвратительный кофе» > «люблю кофе»)
2. Один яркий хук + один-два анкера + мягкий CTA
3. Длина платформ-зависима: Tinder 1-3 строки, Hinge prompts по 1-2 предложения, Mamba — абзац

### Обязательное primary research до запуска
1. **Корпус-анализ** — собрать 200+ публичных мужских профилей (свайп-приложения, TG-каналы знакомств), кодировать атрибуты, выявить паттерны топ-25%. Срок: 2 недели.
2. **Глубинные интервью** — n=10 женщин 22-35 (RU): «по чему вы оцениваете в первые 3 секунды», «что отталкивает». Срок: 2 недели.
3. **Проверка готовности платить** — 50 мужчин ЦА: показать мокап + цену, измерить интент. До запуска MVP.

### Риски рынка
- **Платформенная контратака.** Tinder/Bumble не любят бот-генерацию. Юридического запрета нет, но репутационный риск (медиа-скандал) — реален.
- **«AI-fatigue».** К концу 2026 пользователи могут различать AI-фото без труда → требование к качеству растёт.
- **Этический нарратив.** «Обман на свидании» — журналисты любят такие истории. Подача (помощь в самопрезентации, не обман) критична.

---

## 2. AI Image Engineer: генерация фотографий

### Рекомендация: модель + провайдер
- **Основная модель: PuLID-FLUX** на fal.ai. Лучший на сегодня баланс identity-preservation + photorealism FLUX-базы. ~$0.025-0.04/img.
- **Fallback: InstantID** (fal.ai). Когда PuLID даёт дрифт идентичности — пересчитываем через InstantID. ~$0.015-0.03/img.
- **Провайдер: fal.ai.** Причины: per-image биллинг (предсказуемость), быстрые cold starts (10-20с против 60-120с у Replicate), широкий каталог face-preservation моделей, явная политика «не тренируемся на ваших inputs».

### Pipeline (от video_note до доставки)

```
1. Bot получает video_note → скачивает по file_id → S3 (uploads/{user_id}/{job_id}/source.mp4)
2. Worker подхватывает job:
   a. ffmpeg извлекает 5-8 кадров через равные интервалы
   b. InsightFace detection — фильтрует кадры: лицо ≥120px, не размыто, открытые глаза
   c. Топ-3 разнокачественных кадра → ref_set
3. Для каждого из 5 целевых сценариев (outdoor / hobby / social / studio / casual):
   a. Сборка промпта по шаблону (см. skill /generate-image-prompt)
   b. fal.ai PuLID-FLUX call с ref_set + prompt
   c. CodeFormer face restoration (опционально, мягкий)
   d. Auto-quality check: лицо детектируется? похоже на референсы (face embedding cosine > 0.55)? → если нет, ретрай через InstantID
4. 5 готовых изображений → S3 (results/{user_id}/{job_id}/{n}.jpg)
5. Bot уведомляет пользователя с альбомом + кнопками "regenerate scene N" и "save"
```

### Cost-модель
Сценарий «средний пользователь покупает один набор из 5 фото»:
- 5 генераций × $0.03 = $0.15
- + ~20% retry rate (1 ретрай) = $0.18
- + хранение S3 (90 дней TTL): $0.001
- + LLM на промпт-сборку: $0.002
- **Себестоимость генерации одного набора: ~$0.18-0.22** (~14-17 руб.)

При продаже за 50 Stars (~$0.65 нам после Telegram cut на mobile) — gross margin ~70%.

### Quality strategy («не выглядит как AI»)
- Identity is king: rejection если cosine similarity < 0.55
- Промпты избегают слов «handsome», «model», «attractive» — генерят пластиковые лица
- Камерные модификаторы: «35mm film», «natural skin texture», «sharp focus» — стабилизируют реалистичность
- Negative prompts всегда: «plastic skin, oversaturated, distorted face, extra limbs, watermark»
- 1 из 5 фото — намеренно «с зерном»/несовершенный для разнообразия

### NSFW и safety
- Pre-upload фильтр: NSFWDetector на референсах ДО загрузки в S3
- Output фильтр fal.ai (встроен) + повторный pass на наших серверах
- Жёсткий блок: дети в кадре, оружие, явная нагота → отказ + лог события

### MVP vs scale
| | MVP (50 gens/day) | Scale (5000 gens/day) |
|---|---|---|
| Воркеры | 2 ARQ воркера на одном VPS | 10+ воркеров, отдельный пул |
| Очередь | Redis | Redis cluster, приоритеты (paid first) |
| Провайдер | fal.ai only | fal.ai + резервный Replicate, авто-failover |
| Кэш | Только результаты | Кэш промежуточных embeddings лиц |
| Хостинг моделей | Только внешний | Рассмотреть self-host PuLID на L40S — экономия от ~$3k/мес расходов |

---

## 3. Telegram Bot Engineer: бот и UX

### Стек
- aiogram 3.x + Python 3.12 + asyncio
- Webhooks (FastAPI mount) — для MVP подойдут polling, но webhooks упрощают наблюдаемость и масштабирование. Перейти к webhooks как только домен с TLS готов.

### FSM-флоу (полный путь пользователя)

```
[Start]
  └─→ /start
      └─→ Welcome + язык (RU/EN)
          └─→ STATE: ConsentRequired
              └─→ Текст согласия + 2 кнопки: «Согласен» / «Подробнее»
                  ├─→ «Подробнее» → политика → возврат
                  └─→ «Согласен» → запись consent → STATE: MainMenu

[MainMenu]
  ├─ «Создать фото» → STATE: AwaitingReferences
  ├─ «Создать био» → STATE: BioWizard
  ├─ «Мои генерации» → история
  ├─ «Купить кредиты» → invoice
  └─ «Удалить мои данные» → подтверждение → erase

[AwaitingReferences]
  └─→ «Пришлите кружок (60с) с разными ракурсами лица ИЛИ 3-5 фото»
      ├─ video_note → валидация (≤60с, ≤640px) → STATE: PreviewRefs
      ├─ photo / media_group → STATE: AwaitingMore (можно ещё или «Готово»)
      └─ другое → «Не понял, нужен кружок или фото»

[PreviewRefs]
  └─→ Превью того, что мы извлекли + «Подтвердить» / «Перезагрузить»
      └─→ Подтвердить → STATE: ChoosingPack
          └─→ «Какой набор? [Базовый 5 фото — 50⭐] [Премиум 10 фото — 90⭐]»
              └─→ Pre-checkout → Payment → STATE: Generating

[Generating]
  └─→ «Готовлю фото… ~60-90с. Сообщу как готово.»
      └─→ Progress message edit каждые 20с (1/5… 2/5… 5/5)
          └─→ media_group с 5 фото + кнопки «Перегенерить N», «Скачать всё», «Создать био»

[BioWizard]  // отдельный flow, см. секцию profile-copywriter
```

### Video_note специфика
- Лимиты: 60 сек, 640×640 максимум, обычно круг.
- Скачивание: `bot.get_file(file_id)` → `bot.download_file(file_path, destination=BytesIO)` → загрузка в S3 (поток, не в RAM)
- Бот **не извлекает кадры сам** — отдаёт worker'у через очередь, бот мгновенно отвечает «принято».
- Метаданные (`video_note.duration`, `video_note.length`) проверяются ДО скачивания.

### Multi-photo upload
- `media_group` приходит как несколько отдельных update'ов — собирать через middleware с буфером 1-2 секунды на media_group_id, затем эмитить единое событие.
- Альтернатива: явная кнопка «Готово» в STATE: AwaitingMore — проще, но менее изящно.

### Long-running UX
- Показываем типизирующее «генерирую…» каждые 15-25с (`bot.send_chat_action`)
- Прогресс-сообщение: «1/5 готово» с edit
- Если генерация >2 мин — отправляем «продолжаем работу, пришлю как только будет готово, можешь закрыть бота»
- При готовности: `send_media_group` + reply на исходное сообщение

### Error states (тексты)
- NSFW: «Не могу обработать это фото — на нём контент, который нарушает правила. Пришли другое.»
- Файл слишком большой: «Этот файл больше 20МБ. Пришли что-нибудь покороче.»
- Provider down: «Сервис генерации временно недоступен, кредиты возвращены. Попробуй через 5 минут.»
- Payment fail: «Оплата не прошла. Кредиты не списаны. Попробуй ещё раз или выбери другой способ.»

### Структура модулей
```
bot/
├── main.py               # entry, dispatcher setup
├── handlers/
│   ├── onboarding.py
│   ├── upload.py
│   ├── generation.py
│   ├── bio.py
│   ├── payment.py
│   └── settings.py       # delete data, language
├── states.py             # StatesGroup definitions
├── middlewares/
│   ├── consent.py        # gate non-consented users
│   ├── antiflood.py
│   ├── media_group.py    # buffering
│   └── i18n.py
├── keyboards/
└── texts/                # RU + EN templates
```

---

## 4. Backend Engineer: бэкенд и данные

### Топология сервисов
**Один монорепо. Три процесса в Docker Compose:**
1. `bot` — aiogram dispatcher с webhook-endpoint, монтированным в FastAPI
2. `api` — FastAPI: админ-API + payment webhooks + health
3. `worker` — ARQ воркер, обрабатывает generation jobs

Все процессы используют общие модели (SQLAlchemy), очередь (Redis), стор (Postgres + S3).

**Почему ARQ, не Celery:** native asyncio (один event loop стек со всем приложением), проще конфиг, меньше boilerplate. Celery становится осмысленным от ~50 воркеров; до этого — overkill.

### Domain model (ключевые таблицы)

```sql
users
  id (uuid PK)
  telegram_id (bigint unique)
  username (text)
  language (text default 'ru')
  created_at (timestamptz)
  banned_at (timestamptz nullable)

consents
  id (uuid PK)
  user_id (FK users)
  type (text: 'biometric_processing' | 'tos' | 'privacy')
  version (text — версия документа)
  text_hash (text — sha256 показанного текста)
  granted_at (timestamptz)
  revoked_at (timestamptz nullable)

uploads
  id (uuid PK)
  user_id (FK)
  type (text: 'photo' | 'video_note')
  s3_key (text)
  original_size_bytes (int)
  duration_sec (int nullable)
  status (text: 'received' | 'processed' | 'failed' | 'deleted')
  created_at, processed_at, deleted_at

generation_jobs
  id (uuid PK)              -- idempotency key
  user_id (FK)
  upload_ids (uuid[])
  pack_type (text: 'basic' | 'premium')
  prompt_template_id (FK)
  status (text: 'queued' | 'processing' | 'partial' | 'completed' | 'failed' | 'refunded')
  cost_credits (int)
  created_at, started_at, finished_at
  error_message (text nullable)

generated_images
  id (uuid PK)
  job_id (FK)
  scene_type (text: 'outdoor' | 'hobby' | …)
  s3_key (text)
  model_used (text)
  identity_score (float)     -- cosine sim к референсам
  user_picked (bool default false)
  created_at, deleted_at

bio_versions
  id (uuid PK)
  user_id (FK)
  inputs (jsonb)             -- ответы на 5-8 вопросов wizard
  variants (jsonb)           -- [{register, text, hash}]
  user_picked_index (int nullable)
  created_at

prompt_templates           -- редактируется в админке
  id (uuid PK)
  name (text)
  scene_type (text)
  template (text)
  active (bool)
  created_at

credits_balance
  user_id (FK PK)
  balance (int)
  updated_at

transactions               -- APPEND-ONLY ledger
  id (uuid PK)
  user_id (FK)
  type (text: 'purchase' | 'spend' | 'refund' | 'bonus' | 'adjustment')
  amount_credits (int)       -- знаковое
  amount_stars (int nullable)
  external_charge_id (text nullable, unique для purchase)
  ref_job_id (uuid nullable)
  created_at
  -- НЕТ updated_at, НЕТ delete

subscriptions              -- если решим запускать с подпиской
  id (uuid PK)
  user_id (FK)
  plan (text)
  provider (text: 'tg_stars')
  external_sub_id (text)
  current_period_start, current_period_end
  status (text: 'active' | 'cancelled' | 'past_due')

admin_audit_log
  id (uuid PK)
  admin_email (text)
  action (text)
  target_type (text), target_id (text)
  before (jsonb), after (jsonb)
  created_at
```

Текущий баланс кредитов = `SUM(amount_credits)` по transactions, кэшируется в `credits_balance` для быстрых чтений.

### Критические потоки

**Upload flow:**
```
bot.handle_video_note → POST /api/uploads
  → создать upload row (status=received)
  → стримить файл в S3
  → обновить status=processed
  → enqueue ARQ job: extract_face_refs(upload_id)
  → ответить bot OK
```

**Generation flow:**
```
bot.handle_pack_choice → проверить credits_balance
  → если < cost: → invoice flow
  → если ≥ cost: создать generation_job (status=queued)
  → INSERT transaction(spend) atomically с пересчётом баланса
  → enqueue ARQ job: process_generation(job_id)
  → bot отправляет «обрабатываю»
worker.process_generation:
  → load refs from S3
  → for scene in [5 scenes]:
       → call fal.ai
       → on success: INSERT generated_image
       → on fail: retry 1x с InstantID
  → if все OK: status=completed → notify bot via internal HTTP
  → if частично: status=partial → пропорциональный refund в ledger
```

**Payment webhook (Stars):**
```
POST /webhooks/telegram/payment (signed by Telegram)
  → verify signature
  → check transactions for external_charge_id (idempotency)
  → if exists: 200 OK no-op
  → else: INSERT transaction(purchase) → grant credits → notify bot
```

### Внешние интеграции и секреты
- **fal.ai API key** — в `prompt_templates`-стиле таблице `service_configs` (encrypted), редактируется в админке. Worker подхватывает через DI.
- **Telegram bot token** — env var (не меняется).
- **YooKassa (если добавим)** — service_configs.
- **Sentry DSN, S3 creds** — env vars.

### Failure modes и recovery
| Ситуация | Что делаем |
|---|---|
| fal.ai timeout | retry 2x с экспон. backoff, потом fallback на InstantID, потом fail job + refund |
| Частичная генерация (3/5) | `status=partial`, пропорциональный refund (2/5 кредитов), уведомить пользователя |
| Payment webhook потерян | Daily reconciliation job сравнивает с TG export, если найден missing → манульная вставка через админку |
| Worker упал mid-job | ARQ retry. Если `status=processing` >10min без update → cron reaper переводит в `failed` + refund |
| S3 недоступен | upload отклоняется на этапе intake; уже принятые jobs остаются в queue до восстановления |

### MVP shortcuts
- Single-process Postgres (без репликации)
- Один admin-аккаунт (env-defined)
- Без CDN — отдаём через бэкенд через signed S3 URL
- Без ETL/data warehouse — финансовая статистика из ledger напрямую

---

## 5. Admin Panel Dev: админка

### Стек
**Next.js 15 (App Router) + shadcn/ui + TanStack Query + TanStack Table.** Не Refine — наш кейс не чисто-CRUD (есть кастомные финансовые виджеты, ручные операции с балансом, превью генераций), кастомный UI окупается. NextAuth для логина.

### MVP-экраны
| Экран | Данные | Действия |
|---|---|---|
| **Dashboard** | Сегодня: DAU, новые регистрации, генераций, выручка в Stars и ₽ эквиваленте, error rate, средняя цена генерации | — |
| **Users (list)** | Поиск по telegram_id/username, фильтры (banned, plan, signup date) | bulk: ban/unban; CSV export |
| **User detail** | Карточка + история uploads, jobs, transactions, consents | refund, manual credit, ban, force erase, view generated images (с audit) |
| **Finance** | Графики выручки/refund по дням/неделям; reconciliation status (mismatches алерт) | trigger reconciliation job |
| **Generation jobs** | Таблица всех job'ов с фильтрами (status, model, cost) | retry failed; view ref+results |
| **Config** | Service configs (API keys, masked); pricing (credits per pack, Stars price); prompt templates (CRUD) | edit с обязательным confirm + audit |
| **Audit log** | Append-only лог админ-действий | — |

### Auth
- NextAuth.js, провайдер: email magic-link через Resend (минимум setup) ИЛИ Google OAuth
- Single tenant в MVP, но БД готова к multi-admin
- MFA рекомендуем с самого начала (TOTP)
- IP allowlist на уровне reverse proxy (опционально)

### Dashboard виджеты
- **Funnel сегодня:** Старт → Согласие → Первая загрузка → Первая оплата → Доставка
- **Cost vs Revenue:** Сегодня потратили на fal.ai $X, заработали $Y, маржа Z%
- **Queue depth:** текущий размер очереди ARQ
- **Error budget:** количество failed jobs / total за 24ч

### Config UI
- Все API-ключи **маскируются по умолчанию**, reveal-on-click пишет в audit log
- Изменение цены/промпта требует двойного подтверждения с показом diff
- Feature flags — простые boolean toggles, при изменении — broadcast в Redis pub/sub, бот перечитывает

### API контракт
- REST на `/api/admin/*` под NextAuth session
- Pagination через cursor (большие таблицы)
- Все мутации возвращают новое состояние объекта + record audit_log на стороне backend

### Out of MVP
- Сегментация юзеров для маркетинга
- A/B-эксперименты с UI
- Multi-tenant
- Сложная аналитика (cohort retention) — данные есть в ledger, но визуализация позже

---

## 6. Payments Engineer: монетизация

### Стратегия провайдеров
- **Telegram Stars — обязательно.** Цифровые товары (AI-генерации) на iOS/Android только через Stars. Это правило Telegram, нарушение → бан бота.
- **Эффективная комиссия: ~32% на mobile** (Apple/Google 30% + Fragment 2-3%). На Telegram desktop через TON — лучше.
- **YooKassa/Stripe — НЕ добавляем для генераций.** Бесполезно: запрещено правилами TG для digital goods. Имеет смысл, только если в будущем продаём «офлайн-консультации с фотографом» — это physical service.
- **TON напрямую** — рассмотреть к v2 для пользователей-крипто-нативов, до 10% юзеров возможно.

### Pricing (рекомендация)
**Кредитная модель + опциональная подписка.**

| Пакет | Цена | Что внутри | Себестоимость | Маржа |
|---|---|---|---|---|
| Try (one-time) | 50 ⭐ ≈ ₽45 | 1 генерация (5 фото) + 1 био | ~₽15 | ~67% |
| Standard | 200 ⭐ ≈ ₽180 | 5 генераций | ~₽75 | ~58% |
| Pro | 400 ⭐ ≈ ₽360 | 12 генераций | ~₽180 | ~50% |
| Sub Monthly | 300 ⭐/мес | 8 генераций/мес | ~₽120 + churn | tbd |

(Курс Stars: ~$0.013 net us per Star на mobile после 32% cut, ~$0.018 на desktop; для расчётов взяли усреднённое ₽0.9 нам с ⭐.)

**Почему так:**
- Try-пакет = низкий барьер для конверсии (психологическая цена < 50 ⭐ = ₽50)
- Standard — самый продаваемый, выгодный per-unit
- Sub — для retention; не основной revenue в MVP, но фундамент для LTV

### Telegram Stars Subscriptions
- API: `core.telegram.org/api/subscriptions`
- Renewal-webhook → запись в transactions → продление period
- Cancellation: пользователь сам в Telegram UI, нам приходит webhook
- Dunning: не нужен — Stars либо есть, либо подписка авто-cancel

### Refund policy
- **Автоматический рефанд:** generation полностью failed → 100%; partial (3/5) → 40%
- **По обращению:** в течение 24ч после генерации, если пользователь жалуется на качество — полный refund первые 3 раза, потом review
- **Fraud:** ручной refund через админку с записью в audit
- **Технически:** Telegram Bot API `refundStarPayment(user_id, charge_id)` — мгновенно

### Reconciliation
Daily cron в 3:00 UTC:
1. Pull список Stars-charges из Telegram (через bot API или Fragment)
2. Compare с `transactions WHERE type='purchase' AND created_at > yesterday`
3. Mismatches → алерт в админку + Slack/email

### Compliance подводные камни
- ❌ **Не пытаться** продавать Stars-эквивалент через Stripe/YooKassa чтобы обойти 32% — Telegram банит за это
- ❌ **Не вводить** «дополнительные кредиты за дополнительный платёж в крипте» — серая зона
- ✅ **Можно**: free trial (1 бесплатная генерация на регистрацию)
- ✅ **Можно**: реферальные кредиты (до лимита, документировать в ToS)

---

## 7. Profile Copywriter: генерация био

### Подход: гибрид «конструктор + LLM-полировка»
**Чистый LLM** — генерит шаблонно, легко детектируется. **Чистый конструктор** — выглядит как mad-libs, неестественно.

**Решение:** библиотека модулей (хуки, анкеры, закрытия) собрана вручную из настоящих профилей; LLM используется как «связыватель» — комбинирует выбранные модули, добавляет специфики из ответов пользователя, делает passes на «де-AI-фикацию».

### Wizard вопросы (5-8, цель ≤3 минуты)
1. Сколько лет / в каком городе живёшь?
2. Чем зарабатываешь (одной фразой, как сказал бы другу — не как в LinkedIn)?
3. Назови 2-3 конкретных вещи, которые ты делаешь по выходным
4. Что-то странное про тебя, что мало кто знает?
5. Какой ты в первый час знакомства: спокойный наблюдатель / пытаешься рассмешить / задаю вопросы / другое?
6. Что точно НЕ хочешь чтобы про тебя думали (например, «корпоративный»)?
7. Платформа: Tinder / Bumble / Hinge / Mamba / другое?
8. Тон, который ближе: ироничный / тёплый / прямой?

### Структура библиотеки
```
bio_modules/
├── hooks/         # ~80 шт., 4 регистра × 20
│   ├── ironic/
│   ├── earnest/
│   ├── factual/
│   └── weird/
├── anchors/       # ~120 шт., теги по сферам
│   ├── activity/  (спорт, готовка, путешествия...)
│   ├── work/
│   ├── place/
│   └── trait/
├── closers/       # ~40 шт.
│   ├── question/  (мягкий CTA — задаёт вопрос)
│   ├── invitation/
│   └── statement/
└── platform_constraints.yaml   # длина, эмодзи, формат
```

**Источник библиотеки:** ручная курация на этапе MVP — нанимаем 2-3 копирайтера на 2 недели разобрать 200+ собранных корпусов профилей и переписать в модули с пометками тона/контекста. Без скрапа реальных профилей в продакшен — это и юридически, и этически проблематично.

### Алгоритм генерации
```
1. Load wizard inputs
2. Map persona → registers (например: «спокойный наблюдатель» + «ироничный» → registers=[ironic, factual])
3. For each variant (3 штуки):
   a. Pick 1 hook from registers[i % len]
   b. Pick 1-2 anchors matching user's activities
   c. Pick 1 closer matching closing preference
   d. LLM call (Claude Haiku или GPT-4o-mini): «Combine these modules into a {platform} bio for {persona}. Inject these specifics: {wizard inputs}. Constraints: {platform constraints}. Style guide: {anti-AI rules}»
   e. Post-process: lowercase некоторые предложения random, проверить на запрещённые слова, проверить длину
4. Auto-detection check: запустить через локальный AI-detector (например, через GPTZero-like classifier on-device)
5. Return 3 variants с registers tags
```

### Anti-detection эвристики
**Запрещённые слова/обороты** (regex check):
- «passionate», «journey», «elevate», «navigate», «in a world where», «I'm not just X, I'm Y»
- РУ: «многогранный», «гармоничная личность», «открытый к новому», «жизненный путь»

**Структурные правила:**
- Не более 1 emoji
- Запрет на параллельные конструкции («I love X, I love Y, I love Z»)
- Минимум одно incomplete sentence или фрагмент
- Lowercase начало хотя бы одной фразы (опционально, по тону)

### Variant strategy
3 варианта: ironic / earnest / dry. UI:
```
[Вариант 1: ироничный]
{text}
👍 Этот   🔄 Перегенерить   ✏️ Доработать вручную

[Вариант 2: тёплый]
...
```

### Платформа в MVP
**Только Tinder и Mamba** в v1. Hinge prompts требуют отдельной модели (отвечать на вопросы), это +неделя работы — отложить.

### Quality control loop
- Random sample 5% сгенерированных bio → ручной review раз в неделю первый месяц
- Метрика: «% сохранённых пользователем» (proxy для качества)
- Если падает <60% — пересмотр модулей

---

## 8. Privacy & Security Reviewer: соответствие нормам

### Юридическая классификация
- **Фото лица + видео = биометрические ПД** под ФЗ-152 ст. 11
- В РФ требуется: согласие в письменной форме (электронной с УКЭП формально, но в практике — explicit click + audit). С 2023 — отдельный закон 152-ФЗ обновлён, биометрия требует **отдельного согласия с конкретными целями**
- **Уведомление Роскомнадзора** об обработке ПД — обязательно ДО начала работы (форма Р20001). Срок рассмотрения 30 дней.
- GDPR (если будут EU-пользователи): Art. 9 special category, требует explicit opt-in + DPIA + DPO при scale

### Consent flow (что показываем перед первой загрузкой)
**Текст согласия должен явно содержать:**
1. Кто оператор (юр. лицо)
2. Какие данные собираем (фото лица, видео-кружки, telegram_id)
3. Цели: «генерация изображений с использованием AI-моделей», «формирование текста-описания»
4. Кому передаём: «провайдеру AI-генерации (fal.ai Inc., USA) — данные передаются за пределы РФ»  ← **критично, отдельный пункт**
5. Срок хранения: «исходники — 7 дней, сгенерированные результаты — 90 дней»
6. Право отозвать согласие и удалить данные
7. Контакт для жалоб

**В UI:** чекбокс не пред-отмеченный, кнопка «Согласен» + ссылка «Подробнее». Хранить: timestamp, версию текста, hash показанного текста, telegram_id.

### Retention policy
| Данные | TTL | Обоснование |
|---|---|---|
| Original uploads (видео, фото) | 7 дней после успешной генерации | Минимально необходимо для возможности перегенерации |
| Извлечённые face-references | 30 дней | Чтобы перегенерить новые наборы без повторной загрузки |
| Generated images | 90 дней | Юзеру нужно успеть скачать; после — удалить |
| Bio variants | бессрочно (текст, не биометрия) | — |
| Transactions ledger | бессрочно (требование бухучёта) | — |
| Consents | пока пользователь существует + 3 года после удаления | Доказательство согласия |
| Logs с PII | scrub at logger; raw — 30 дней | — |

### Right to erasure
**Бот команда `/delete_my_data`:**
1. Подтверждение
2. Backend: trigger `erase_user(user_id)`:
   - DELETE из uploads, generated_images (физически из S3 + row delete)
   - ANONYMIZE users row (telegram_id → NULL, username → NULL, status → 'erased')
   - Transactions остаются (юр. требование), но user_id обезличен (на FK reference на anonymized user)
   - Consents — оставить с пометкой revoked_at
3. SLA: ≤ 24 часа полное удаление, включая бэкапы

**Бэкапы:** Postgres dumps хранят 30 дней; пользователь информируется что полная elimination из бэкапов в течение 30 дней. Это OK по ФЗ-152 — «технологически разумный срок».

### Третьи стороны
- **fal.ai** — США. Их ToS (verify quarterly): «не используем inputs для тренировки». Подписать DPA не обязательно по их условиям, но запросить — да.
- **Replicate** (если fallback) — модель-зависимо. На некоторых моделях есть `--disable-safety-checker` и hidden retention. Проверять model card каждой используемой модели.
- **Telegram** — оператор связи, не наш processor. Они хостят файлы временно (file_id остаётся ~24ч). Скачиваем максимально быстро.

### Внутренний access control
- Админка показывает фото только в user-detail view, после явного клика «Показать загрузки»
- Каждый клик «показать» → запись в admin_audit_log (admin_email + user_id + timestamp + action='view_uploads')
- Мониторинг аномалий: алерт если один админ за день смотрит >50 разных юзеров

### TOP 5 RED FLAGS (блокеры запуска)
🔴 **1.** Согласие сделано общим («согласен с правилами») вместо отдельного на биометрию
🔴 **2.** Отсутствие функции реального удаления данных (только soft delete flag)
🔴 **3.** Логирование file_id или URL фото в plaintext logs (Sentry, stdout)
🔴 **4.** Отсутствие уведомления Роскомнадзора до запуска (штраф до ₽500k)
🔴 **5.** Использование image-gen провайдера, в чьих ToS не отрицается тренировка на inputs

### Минимум для MVP-launch (всё обязательно)
- ✅ Bot consent flow с правильным текстом
- ✅ TTL и delete jobs работают
- ✅ `/delete_my_data` команда работает end-to-end
- ✅ Подача в Роскомнадзор (можно начать процесс параллельно с разработкой)
- ✅ Privacy policy и ToS опубликованы (URL в боте)
- ✅ Юр. лицо или ИП-оператор оформлен
- ✅ Договор с fal.ai (или письменное подтверждение их no-training политики)

### Что можно отложить
- ❌ DPO (нанимать после 5k активных юзеров)
- ❌ Полный DPIA (нужен для EU-расширения)
- ❌ ISO/SOC сертификации
- ❌ Дашборд privacy-метрик (можно делать по ad-hoc запросу)

---

## 9. DevOps Engineer: инфраструктура

### MVP топология (~$80-150/мес)
**Один VPS Selectel или Hetzner** (RU/EU соответственно):
- 4 vCPU / 8GB RAM / 100GB SSD: ~$25/мес
- На нём через Docker Compose: bot, api, worker, redis, nginx
- Postgres → **Selectel Managed Postgres** (RU) или **Neon/Supabase** (EU): ~$15-25/мес
- S3 → **Selectel Object Storage** (RU) или **Cloudflare R2** (no egress fees): ~$5-10/мес

### Почему НЕ self-host Postgres
- Бэкапы, мониторинг, версии — managed это всё даёт за $20
- При downtime VPS — БД не теряем
- Это main thing, не хочется чинить ночью

### CI/CD
- **GitHub Actions**:
  - **PR**: lint (ruff), типы (mypy), тесты (pytest), build Docker image (без push)
  - **Main**: build + push в GHCR (или Selectel Registry), deploy в staging автоматически, smoke-test, **manual gate**, deploy в production
  - **Migrations**: отдельный step `alembic upgrade head` ДО app start (init-container или pre-deploy hook)

### Observability (~$0-50/мес)
- **Sentry** (free tier хватит): error tracking, обязательно. Scrub PII в `before_send`.
- **Метрики**: prometheus_client в коде → экспорт → Grafana Cloud free tier (10k series). Главные:
  - `generation_jobs_total{status,model}`
  - `generation_duration_seconds`
  - `image_gen_cost_usd_total`
  - `queue_depth`
  - `payment_webhook_events_total{provider,status}`
- **Логи**: stdout JSON → Loki (на том же VPS) ИЛИ просто `journalctl` для MVP, тревоги в Sentry

### Secrets
- Для MVP: `.env` на VPS (chmod 600, отдельный пользователь), бэкап в 1Password
- В коде — pydantic-settings с строгим required
- Rotation: квартально для image-gen ключей, при подозрении — мгновенно
- **НЕ** в git, **НЕ** в Docker images

### Backups
- **Postgres**: managed → автоматические daily snapshots, 7 дней retention; + weekly logical dump в S3 (cross-region)
- **S3**: object versioning + lifecycle (delete versions >30 дней)
- **Restore drill**: ежемесячно, восстановить snapshot в staging, проверить smoke

### Scale path (триггеры, не даты)
| Триггер | Действие |
|---|---|
| Worker CPU >80% устойчиво | Вынести worker на отдельный VPS, +2 instance |
| Bot RPS >50 | Перейти полностью на webhooks, добавить второй bot instance за load balancer |
| Image-gen spend >$2k/мес | Оценить self-hosted PuLID на L40S через RunPod |
| DB размер >50GB | Архив старых generation_jobs, рассмотреть partitioning |
| Generated images >10TB | CDN (Cloudflare) перед S3 |
| Команда >5 человек | Выделенный staging environment, feature envs |

### RU-специфика
- **Stripe заблокирован для RU юр. лиц** → Stars-only монетизация (что и так требуется TG для digital)
- **Hosting jurisdiction**: для RU-аудитории и ФЗ-152 — обязательно хранение ПД на территории РФ. Selectel — да. Hetzner DE — нет (но можно для не-RU юзеров через сегментирование БД, MVP не стоит)
- **CDN**: Cloudflare работает, но реклама/аналитика блокируются → не критично для бэкенда, критично для admin-панели если она доступна публично
- **Image-gen**: fal.ai не блокирует RU IP (на момент проверки), но платёж через VISA/MC из РФ невозможен → счёт через юр. лицо в Казахстане/Грузии или crypto

---

## 10. QA Test Engineer: тестирование

### Test pyramid для проекта
- **Unit (~65%)**: prompt builders, ledger math (балансы), валидаторы upload, хендлеры middlewares
- **Integration (~30%)**: handler → DB → queue, payment webhook → ledger, generation worker с моком fal.ai но реальным S3+DB
- **E2E (~5%)**: реальный staging Telegram-бот, sandbox payment

### Critical path tests для MVP (must-have, блокеры релиза если падают)

**Bot:**
1. Onboarding с consent → юзер не может загрузить до consent grant
2. Video_note >60s отклоняется до S3 upload
3. Multi-photo media_group собирается в один upload
4. `/delete_my_data` end-to-end чистит DB + S3

**Generation:**
5. Полный happy path: upload → enqueue → worker → 5 images → notify
6. Provider timeout → fallback на InstantID → success
7. Все 5 retries проваливаются → status=failed → пропорциональный refund в ledger

**Payments:**
8. successful_payment webhook → ledger insert → grant credits → notify (с моком Stars)
9. Replay того же `telegram_payment_charge_id` → no double credit (idempotency)
10. Refund flow → ledger reversal entry → credits revoked

**Admin:**
11. Изменение API key через config → audit log запись с before/after (masked)
12. View user uploads → audit log запись

### Mocking external services
- **fal.ai/Replicate**: `respx` или `pytest-httpx` — mock в HTTP layer, фикстуры со статичными PNG для проверки pipeline
- **Telegram Bot API**: `aiogram-tests` или `aresponses`. Для FSM тестов — используем `MemoryStorage` (не Redis) в test config
- **Telegram Stars**: бот-API имеет test-mode с тестовым provider_token, но для unit/integration — мок `successful_payment` event
- **S3**: `moto` (in-memory S3 mock) для unit, реальный MinIO в Docker для integration

### Data setup
- **factory-boy** + **pytest-factoryboy** для фабрик User, Upload, Job, Transaction
- **testcontainers-python** — real Postgres + Redis в integration tests. Запускаются через `pytest-docker` или ручной fixture
- БД пересоздаётся per-test для integration; per-class для unit (быстрее)

### Manual QA scope
**Что нельзя автоматизировать разумной ценой:**
- Реальный UX в Telegram (как выглядят сообщения, кнопки, скорость)
- Реальный платёж через Stars (нужен реальный TG-аккаунт)
- Качество сгенерированных фото (визуальная оценка человеком)
- Реальное время отклика fal.ai под нагрузкой

**Подход:** dedicated staging бот, чек-лист `/tg-bot-flow-test` (см. skills/), ручной прогон перед каждым релизом первый месяц. После 5+ релизов без regression — раз в спринт.

### Pre-release checklist (для каждого деплоя в prod)
1. ✅ Все автоматические тесты зелёные (CI gate)
2. ✅ Migration dry-run в staging прошёл
3. ✅ Smoke test на staging-боте: /start → upload → mock-payment → mock-generation
4. ✅ Sentry за последние 24ч без новых критических ошибок в staging
5. ✅ Reconciliation последняя ночь — без mismatches
6. ✅ Manual chek изменённых user-facing сообщений (грамотность RU/EN)
7. ✅ Rollback план: предыдущий image tag готов

### Test environment strategy
- **Один staging environment** для MVP (отдельный VPS, отдельный test bot, отдельная DB)
- **Test payments**: Stars test-mode + sandbox provider_token, не реальные деньги
- **Test generations**: переменная окружения `IMAGE_GEN_MODE=mock` → возвращает заранее подготовленные PNG за 2 секунды без вызова провайдера
- **Feature envs** — overkill для MVP

---

## 11. Phased Delivery Plan

### Этап 0: Pre-work (1-2 недели, до начала разработки)
**Параллельно команда:**
- Юр. оформление: ИП/ООО, договор с банком на приём от Telegram (Fragment/Cyprus юр. конструкция или RU agent)
- Подача в Роскомнадзор (форма Р20001)
- Primary research: корпус 200+ профилей, n=10 интервью с женщинами ЦА, n=50 опрос интент-к-покупке
- Закупка: VPS, домен, fal.ai аккаунт, Sentry, Selectel S3
- Hire: 2-3 копирайтера на 2 недели для bio-modules library

### Этап 1: MVP Core (4-6 недель)
**Неделя 1-2: фундамент**
- Skeleton repo: bot + api + worker, Docker Compose, alembic, базовые миграции
- Auth + admin login (NextAuth)
- БД: users, consents, uploads, transactions

**Неделя 3-4: генерация**
- Upload flow (video_note + photo) end-to-end
- Worker: ffmpeg + InsightFace face extraction
- fal.ai integration с PuLID-FLUX (один сценарий — outdoor)
- Отдача результата в бот

**Неделя 5: платежи**
- Telegram Stars integration (one-time purchases)
- Ledger + idempotency
- Базовый refund flow

**Неделя 6: остальные сценарии + bio**
- Все 5 сценариев генерации
- Bio wizard + LLM integration с базовой библиотекой модулей
- Минимальная админка (dashboard + users + finance)

### Этап 2: Pre-launch hardening (2 недели)
- E2E тесты по чек-листу
- Privacy review по red flags
- Reconciliation job + админка
- Sentry + метрики настроены, alerts работают
- Backup + restore drill
- Закрытое beta-тестирование на 20 пользователях (друзья + первые fans)

### Этап 3: Soft launch (2 недели)
- Открыть бота для ~100 пользователей через 1 канал
- Daily monitoring всех метрик, отзывов
- Быстрые итерации на промптах и текстах бота

### Этап 4: Public launch + marketing
- (Здесь подключается отдельный Growth-агент, которого мы пока пропустили — добавим в .claude/agents/)
- Подписки, реферальные механики
- A/B на pricing

### Cumulative cost до public launch
- Разработка: команда 2-3 человека × 8-10 недель = основной cost
- Pre-launch инфра+сервисы: ~$300-500 (включая research + legal)
- First-month operations при ~500 пользователях / 200 платящих:
  - Image gen: ~$50-100
  - Infra: ~$100
  - Sentry, Grafana: $0 (free tiers)
  - Доменишко, лиц. вопросы: ~$50
  - **~$200-300/мес**

---

## 12. Open Questions & Risks

### Open questions для пользователя (нужны ответы перед стартом разработки)
1. **Юр. форма?** ИП на УСН или ООО — повлияет на договорные документы и налоги
2. **Команда?** Кто пишет код (один разработчик full-stack? разделение фронт/бэк?)
3. **Бюджет на pre-launch?** Влияет на: можем ли позволить копирайтеров для library, объём primary research, скорость
4. **Срок до запуска?** Влияет на агрессивность scope cutting в MVP
5. **Резервный план если Telegram забанит бота за нарушение?** (нужна страница оплат прямой ссылкой, веб-приложение как fallback?)
6. **Регион аудитории?** Только RU или сразу EN-бета?
7. **Подписки в MVP или сначала только credit-packs?** (рекомендация — начать с pack-ов, сразу видна выручка)

### Главные риски (ранжированы по impact × probability)

| Риск | Impact | Prob | Митигация |
|---|---|---|---|
| Качество генерации хуже ожиданий, churn высокий | 🔴 Высокий | Средняя | Закладываем 2 недели на prompt tuning после MVP, вкладываемся в сцены, не в количество |
| ФЗ-152 нарушение → штраф/блокировка | 🔴 Высокий | Низкая (если соблюсти checklist) | Подача в РКН, правильный consent, real delete |
| fal.ai меняет ToS / повышает цены 2-3x | 🟡 Средний | Средняя | Готов fallback (Replicate), архитектурная абстракция over provider |
| Telegram банит бот за digital goods вне Stars | 🔴 Высокий | Низкая | НЕ продавать ничего вне Stars, точка |
| AI-fatigue: пользователи различают и отказываются | 🟡 Средний | Растёт со временем | Continuous improvement, не позиционировать как «настоящие» фото — позиционировать как «лучшая версия твоего стиля» |
| Конкурент с большим бюджетом выходит на RU | 🟡 Средний | Высокая | Скорость к рынку — главный moat в первые 6-12 мес |
| Платёжные процессы Stars в РФ ломаются | 🔴 Высокий | Низкая-Средняя | Резервная схема приёма через крипто (TON) |

---

## Что дальше

1. **Перезапусти сессию Claude Code** — кастомные агенты подхватятся, можно будет вызывать каждого отдельно для углубления
2. Прочитай документ, отметь секции, где нужно копнуть глубже
3. Закрой блок «Open Questions» — это разблокирует начало разработки
4. После — начинаем с **Этапа 0: Pre-work** (юридическое + research) параллельно с подготовкой repo skeleton

Когда захочешь начать кодить — скажи «начнём со skeleton», подключим `backend-engineer` и `telegram-bot-engineer` для конкретной реализации.
