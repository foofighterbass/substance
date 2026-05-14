# Security & Privacy Review — AI Dating Profile Booster (MVP)

> Дата: 2026-05-14. Reviewer: privacy-security-reviewer subagent. Объём: ревью кода MVP перед публичным запуском.

## 1. Executive summary

MVP структурно близок к запуску: явный consent-gate, биометрия с TTL и cron-cleanup, идемпотентность платежей, разделение bot/backend/worker, JWT для admin. Однако **два жёстких блокера для RU public launch**:
- (a) нет user-triggered endpoint удаления (ст. 14 ФЗ-152);
- (b) текст согласия декоративный — не содержит обязательных по ст. 9 ч. 4 ФЗ-152 полей и не упоминает трансграничную передачу в fal.ai (США).

Плюс: РКН-уведомление не упомянуто; биометрия в S3/MinIO без SSE; admin login без rate-limit; `username`/`first_name` пользователя хранятся вечно и используются в админ-`ILIKE`-поиске без явного упоминания в consent.

**Рекомендация:** не готов к публичному запуску в текущем виде; ~2-3 дня прицельной работы закрывают блокеры без редизайна.

## 2. ФЗ-152 чек-лист

| # | Требование | Статус | Найдено | Чего не хватает |
|---|---|---|---|---|
| 2.1 | Согласие на биометрию (ст. 11 п. 1) | ⚠️ | Inline-кнопка «Согласен», запись `consent_biometric_at`, серверная проверка перед upload и `POST /v1/generations` ([uploads.py](../../backend/src/api/routers/uploads.py), [generations.py](../../backend/src/api/routers/generations.py)) | Текст согласия неполный (см. 2.3). Технический gate работает. |
| 2.2 | Timestamp согласия | ✅ | `User.consent_biometric_at` ставится в `upsert_user` ([users.py](../../backend/src/api/routers/users.py)) | Версионирования нет (минор — добавить `consent_version`). |
| 2.3 | Содержание согласия (ст. 9 п. 4) | 🔴 | Общая фраза в [bot/i18n/ru.py](../../bot/src/bot/i18n/ru.py): упоминаются «биометрические ПД» и ст. 11, но НЕ указаны: оператор (юр.лицо/ИП и ИНН), цели обработки, перечень данных, перечень действий, обработчик-третье лицо (fal.ai, США), срок хранения (1 час), право и порядок отзыва, контакты | Переписать `start_welcome` + отдельный экран с полным текстом. Это требование закона. |
| 2.4 | Хранение на территории РФ (ст. 18 ч. 5) | ⚠️ | В docker-compose Postgres+MinIO локально (dev OK). Для prod ничего не зафиксировано. `s3_region: "us-east-1"` дефолт в [config.py](../../backend/src/shared/config.py) — обманка | Зафиксировать выбор Selectel/Yandex S3 + Postgres в РФ. |
| 2.5 | Трансграничная передача в США (fal.ai) | 🔴 | Архитектура и `provider-comparison.md` фиксируют fal.ai. Передача байт лица в `provider.generate()` в [tasks.py](../../backend/src/workers/tasks.py) | В согласии явно перечислить страну (США), получателя (fal.ai, Inc.) и цель. Альтернативно — отдельное согласие на трансграничную передачу (ст. 12). До запуска проверить ToS fal.ai на «training on inputs». |
| 2.6 | Уведомление РКН (форма Р20001) | 🔴 | Нигде не упомянуто | Подать уведомление до запуска (~30 дней рассмотрение). Блокер по срокам, не по коду. |
| 2.7 | Право на удаление (ст. 14, 21) | 🔴 | Endpoint `/v1/users/delete` отсутствует; команды `/delete` или `/forget_me` в боте нет. `User.deleted_at` есть, но не используется. `ondelete="RESTRICT"` на FK не даёт физического удаления из-за payments | Сделать `/delete_me`: удалить face_uploads (S3+row), generation_results (S3+row), bio_generations, обнулить username/first_name, проставить `deleted_at`. Payments оставить (бухучёт). SLA — 10 рабочих дней. |
| 2.8 | Retention биометрии 1ч (минимизация) | ✅ | `face_upload_ttl_seconds=3600`, `expires_at` ставится при upload, прямое удаление после успешной генерации, cron каждые 15мин | Покрыто. Минор: при `_mark_failed` не вызывается `_delete_face_upload` — упавшие jobs ждут cron, до 15 мин после expiry. |
| 2.9 | DPO / ответственный | — | Не предусмотрено | На MVP не обязателен (ст. 22.1). |

## 3. GDPR (информативно — EU не таргетируется)

| Пункт | Состояние |
|---|---|
| Art. 9 special category | Биометрия — explicit consent есть структурно, но текст не соответствует Art. 13. |
| Lawful basis | Только consent. Performance of contract не подходит. |
| DPIA | Не выполнено. Для биометрии + face-gen это обязательно перед обработкой (Art. 35). |
| DSAR / Right to erasure | См. 2.7 — endpoint отсутствует. |
| EU representative (Art. 27) | Нет. |
| Cross-border (Art. 44+) | fal.ai в США — SCC или альтернативный механизм. |

Не блокеры для RU-only MVP, фиксируем.

## 4. Security аудит

### 4.1 Логирование

| Что | Статус | Заметка |
|---|---|---|
| `StructlogMiddleware` биндит только `telegram_id` + `update_type` | ✅ | [bot/middleware/logging.py](../../bot/src/bot/middleware/logging.py) — корректно. |
| `bot.starting` логирует `me.username` бота | ✅ | Username самого бота, не пользователя. |
| `username`/`first_name` пользователя в логах бота напрямую не пишутся | ✅ | Только в JSON-телах запросов на `upsert_user`. |
| Telegram message text не логируется | ✅ | Подтверждено grep. |
| Backend `s3.upload` логирует `key=faces/{user_id}/{upload_id}.{ext}` | ⚠️ | [s3.py](../../backend/src/shared/s3.py). Связка user_id ↔ путь к лицу. Митигация: писать `len(key)` или hash. |
| `_mark_failed` пишет `error=error[:2000]` в БД | ⚠️ | [tasks.py](../../backend/src/workers/tasks.py). Может попасть детальный traceback с URL подписанной картинки. Митигация: scrub перед сохранением. |
| Sentry scrub-config | 🔴 | Sentry упомянут как обязательный, но SDK не интегрирован. Если поднимать — обязательно `before_send`. |
| pre_checkout payload | ✅ | `package_id`, не PII. |

### 4.2 Биометрия retention

| Сценарий | Поведение |
|---|---|
| Успешная генерация | `_delete_face_upload` синхронно после commit. ✅ |
| Provider error / unexpected_error | `_mark_failed` НЕ удаляет лицо. Живёт до `expires_at` (1ч) + до следующего cron (15мин) → макс ~1ч15мин. Допустимо, рекомендуется вызов `_delete_face_upload` и в error-paths. |
| Worker крашнулся между put_object и commit | Запись в БД отсутствует → файл-сирота в S3 без `face_uploads` row → cron не подберёт. ⚠️ Рекомендация: S3 lifecycle policy `Expiration: 1 day` как страховка. |
| Worker крашнулся между commit и `_delete_face_upload` | Запись `FaceUpload` остаётся, cron подберёт через ≤15мин. ✅ |
| `cleanup_expired_faces_task` каждые 15 мин | ✅ |
| Тестовое покрытие cleanup-таска | Не нашёл. ⚠️ — добавить smoke-test. |

### 4.3 Authentication / Authorization

| Контроль | Статус | Заметка |
|---|---|---|
| `X-Internal-Token` для bot→backend | ✅ | Shared secret, нет ротации. Если утечёт — атакующий может создавать пользователей, сэтить consent от чужого имени, инициировать генерации. Митигация prod: HMAC с timestamp / mTLS. |
| `ADMIN_JWT_SECRET` | ⚠️ | Required, но размер не валидируется. Рекомендация: `min_length=32`. |
| Admin password — bcrypt | ✅ | Стандартная схема. |
| Создание первого админа | ⚠️ | Endpoint регистрации нет, нужен ручной SQL. Не задокументировано в README. |
| Brute-force на `/admin/auth/login` | 🔴 | Нет rate-limit, lockout, CAPTCHA, лога failed. ~36k попыток/час с одного IP. Митигация: slowapi или Redis-based counter. |
| JWT в httpOnly cookie | ✅ | secure (prod), sameSite=lax. Корректно. |
| Logout очищает cookie | ✅ | |
| JWT exp 60 минут | ✅ | Разумно. |
| CORS на FastAPI | ⚠️ | Не зарегистрирован. Сейчас браузер ходит через Next.js proxy, same-origin — ОК. Зафиксировать политику: backend не светится в браузер напрямую. |

### 4.4 Платежи

| Контроль | Статус |
|---|---|
| Идемпотентность `telegram_payment_charge_id` UNIQUE | ✅ |
| Amount mismatch проверка | ✅ |
| Race condition между параллельными `successful_payment` | ✅ `IntegrityError` catch + повторный SELECT. |
| Self-refund от пользователя | ✅ Бот команды `/refund` не имеет; endpoint под `require_admin`. |
| Quota списывается атомарно | ✅ `with_for_update()`. |
| Логи платежей | ⚠️ Пишется `telegram_payment_charge_id` (provider-side, не PII пользователя), `user_id` internal. Username/first_name не пишутся. |

### 4.5 Trust boundaries и сеть

| Граница | Замечание |
|---|---|
| Bot → Backend | HTTP внутри docker-сети. В prod — TLS у reverse-proxy, закрыть 8000 firewall. |
| Backend → fal.ai | Когда появится реальная интеграция — только HTTPS; логировать hash(face_bytes) и model_id, не байты, не presigned URL. Сейчас в `tasks.py` лицо передаётся как байты (правильно vs URL). |
| Admin → Backend | JWT через Next.js proxy. ✅ |
| MinIO дефолтные creds `minioadmin/minioadmin` | 🔴 prod, ✅ dev. Дополнить README/AGENTS.md жирным предупреждением. |
| S3 SSE | 🔴 `upload_bytes` не передаёт `ServerSideEncryption`. Для биометрии обязательно `AES256` минимум. |
| Presigned URL результата | ⚠️ TTL 3600с. UX-нюанс: после отправки в чат ссылка протухает, юзер видит 404. Не приватность-проблема. |

### 4.6 Третьи стороны

- **fal.ai** — модель пока stub, до запуска выбрать конкретный model card; проверить флаги `enable_safety_checker`, `output_format`, `keep_outputs`; для fal.ai стандартное Terms — input retention 30 дней, нужен `disable_data_retention` или аналог. DPA если есть.
- **Telegram** — обрабатывает username/first_name естественно; передачи нет, мы только получаем.
- **MinIO/managed-S3** — DPA с провайдером (Selectel/VK Cloud имеют стандартный).

## 5. Top-5 блокеров запуска

1. **🔴 Нет endpoint'а удаления данных пользователя (ст. 14 ФЗ-152).** Без него запрос «удалите мои данные» нельзя отработать без ручного SQL → нарушение по факту. **Fix:** `POST /v1/users/{telegram_id}/forget` (internal token), бот-команда `/delete_me` с подтверждением. ~4ч. *backend-engineer + telegram-bot-engineer.*
2. **🔴 Текст согласия не соответствует ст. 9 ч. 4 + не упомянута передача в США.** Без полного текста обработка лица нелегальна. **Fix:** переписать `start_welcome`, добавить «Полный текст согласия» (ссылка/PDF/длинное сообщение). ~2ч + юр.ревью. *profile-copywriter + privacy-security-reviewer.*
3. **🔴 РКН-уведомление не подано.** Без него обработка биометрии — административка (ст. 13.11 КоАП, штрафы до 100k₽ ИП, до 500k₽ юр.лицу). **Fix:** подать форму через pd.rkn.gov.ru. До подтверждения не запускать публично. *юрист/CEO.*
4. **🔴 S3 без SSE для биометрии.** Митигация: SSE-S3 (AES256) на бакете `uploads` либо передавать `ServerSideEncryption=AES256` в `upload_bytes`. ~30мин. *devops-engineer.*
5. **🔴 Brute-force на `/admin/auth/login`.** 0 защиты. **Fix:** rate-limit per IP, лог `admin_login_failed` со счётчиком в Redis. ~1ч. *backend-engineer.*

## 6. Среднесрочные рекомендации (после первого месяца)

- **Audit log** для админ-действий: таблица `admin_audit_log` (admin_id, action, target_id, ip, ts).
- **S3 lifecycle policy** на bucket `uploads` (`Expiration: 1 day`) — страховка от файлов-сирот.
- **IP allowlist** на admin-панель (Nginx или Cloudflare Access).
- **Sentry с `before_send`-scrub** — drop username/first_name, S3-ключи с faces/, Authorization/X-Internal-Token headers.
- **Регулярный re-consent** раз в год + `consent_version`.
- **Versioning согласия**: поле `consent_version` + таблица `consent_history`. Спасает в споре.
- **Outbound audit log**: `outbound_face_audit` (job_id, provider, model_id, bytes_hash, ts).
- **TLS внутри VPC** между bot↔backend↔worker.
- **Тесты на cleanup_expired_faces_task** и `_delete_face_upload` после успеха.
- **Обнуление username/first_name при /delete_me** — anonymization.
- **DPA с image-gen провайдером** в `docs/legal/`.
- **DPIA-документ** `docs/privacy/dpia.md`.

## 7. Что отлично сделано

1. **Явный consent-gate перед любым касанием биометрии.** Кнопка → запись `consent_biometric_at` → ДВА серверных guard'а (`/v1/uploads/face` и `/v1/generations`) с 403 при отсутствии согласия.
2. **Биометрия с TTL + двойной механизм удаления** (прямое после генерации + cron-fallback). Минимизация работает.
3. **Идемпотентность платежей честная** — UNIQUE на provider-side ID, `IntegrityError` race handling, append-only ledger, `with_for_update` на квоте.
4. **Логи бота отдельно без PII** — `StructlogMiddleware` явно перечисляет «никогда не пишем username/first_name/text», grep подтверждает.
5. **Чёткая граница bot ↔ backend ↔ worker ↔ image-gen** — бот не имеет credentials fal.ai, не знает s3-ключей; admin не имеет SQL-доступа; все секреты через env.

## 8. Неожиданные находки

- **`ondelete="RESTRICT"` на `payments.user_id`** ([payment.py](../../backend/src/shared/models/payment.py)) делает физическое удаление невозможным. Это правильно для бухучёта, но `/delete_me` должен делать **анонимизацию**, а не `DELETE FROM users`. Это нужно отразить в политике приватности, иначе пользователь ждёт «полное удаление». Ст. 21 п. 4 ФЗ-152 разрешает сохранять «обезличенные» данные.
- **`username` и `first_name` хранятся в `users` навсегда** и используются для `ILIKE`-поиска в админке ([admin_users.py](../../backend/src/api/routers/admin_users.py)). Текущий consent не упоминает их хранение. Митигация: добавить общую строку «храним username/first_name для поддержки», либо не хранить.
