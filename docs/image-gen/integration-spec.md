# Image-gen integration spec

Спека для backend-engineer. Описывает контракт между приложением и провайдерами генерации (fal.ai, Replicate).

Файлы кода:
- [backend/src/integrations/image_gen/base.py](../../backend/src/integrations/image_gen/base.py) — абстрактный интерфейс
- [backend/src/integrations/image_gen/fal.py](../../backend/src/integrations/image_gen/fal.py) — fal.ai адаптер (сейчас stub)
- [backend/src/integrations/image_gen/replicate.py](../../backend/src/integrations/image_gen/replicate.py) — Replicate адаптер (сейчас stub)
- [backend/src/integrations/image_gen/factory.py](../../backend/src/integrations/image_gen/factory.py) — выбор провайдера по env `IMAGE_GEN_PRIMARY`

Параллельные документы:
- [provider-comparison.md](provider-comparison.md) — метод выбора провайдера на основе теста
- [prompt-templates.md](prompt-templates.md) — промпт-шаблоны по архетипам

## 1. Унифицированный интерфейс

```python
class ImageGenProvider(abc.ABC):
    async def generate(self, request: GenerationRequest) -> GenerationResponse: ...
    async def health_check(self) -> bool: ...

    @property
    def provider_name(self) -> str: ...
```

`GenerationRequest` (dataclass):
| Поле               | Тип            | Назначение                                                                |
|--------------------|----------------|---------------------------------------------------------------------------|
| `job_id`           | `uuid.UUID`    | Идемпотентность; провайдер обязан использовать как seed для request-id    |
| `face_image_bytes` | `bytes`        | Single face reference (для MVP — одно фото; multi-ref в v2)               |
| `face_content_type`| `str`          | `image/jpeg` / `image/png` / `video/mp4`                                  |
| `prompt`           | `str`          | Готовый prompt (см. prompt-templates.md по архетипу)                      |
| `negative_prompt`  | `str`          | Defaults определены в шаблонах                                            |
| `n_images`         | `int`          | 1-8. Провайдер должен сделать N отдельных вызовов или batch              |
| `width`, `height`  | `int`          | 768×1024 по умолчанию (вертикальный формат для дейтинг-апп)               |
| `seed`             | `int \| None`  | None → провайдер сам выбирает; фиксированный → детерминизм                |
| `extra_params`     | `dict`         | Провайдер-специфичные параметры (LoRA, refiner, style_strength)           |

`GenerationResponse`:
| Поле          | Тип                  | Описание                                                                |
|---------------|----------------------|-------------------------------------------------------------------------|
| `job_id`      | `uuid.UUID`          | Эхо из запроса                                                          |
| `images`      | `list[GeneratedImage]`| Готовые изображения. Длина может быть < n_images если часть зарезана NSFW |
| `cost_usd`    | `float \| None`      | Стоимость вызова в USD (для трекинга unit-economics)                    |
| `provider`    | `str`                | `"fal"` / `"replicate"`                                                 |
| `model_id`    | `str`                | Конкретный использованный model ID (`fal-ai/instantid`, `lucataco/pulid-flux`) |

`GeneratedImage`:
| Поле             | Тип    | Описание                                                |
|------------------|--------|---------------------------------------------------------|
| `image_bytes`    | `bytes`| Готовый JPEG/PNG. Backend сам кладёт в S3               |
| `content_type`   | `str`  | По умолчанию `image/jpeg`                               |
| `width`, `height`| `int?` | Реальные размеры (могут отличаться от запрошенных)     |
| `seed`           | `int?` | Реальный seed для воспроизводимости                     |
| `provider_metadata`| `dict`| Сырые метаданные от провайдера (для admin/debug)        |

## 2. Mapping `PromptSpec` → провайдер-специфичные параметры

### fal.ai (PuLID-FLUX как primary)

Endpoint: `https://fal.run/fal-ai/pulid` (через `fal-client`).

| Наш параметр        | fal.ai параметр                     | Заметки                                       |
|---------------------|-------------------------------------|-----------------------------------------------|
| `face_image_bytes`  | `face_image` (URL после S3 upload)  | fal не принимает raw bytes, надо presigned URL|
| `prompt`            | `prompt`                            | Прямой mapping                                |
| `negative_prompt`   | `negative_prompt`                   | Прямой mapping                                |
| `width`, `height`   | `image_size: {width, height}`       | fal любит preset names тоже                   |
| `n_images`          | `num_images`                        | До 4 за один вызов; больше — несколько вызовов|
| `seed`              | `seed`                              |                                               |
| `extra_params.id_weight` | `id_weight`                    | 0.0-1.0, default 0.8 (сила идентичности)      |
| `extra_params.guidance_scale` | `guidance_scale`           | 4.0 для PuLID-FLUX                           |
| `extra_params.num_inference_steps` | `num_inference_steps` | 20-30                                        |

Fallback: `fal-ai/photomaker-v2` если PuLID даёт плохую идентичность.

### Replicate (если IMAGE_GEN_PRIMARY=replicate или fallback)

Slug: `zsxkib/instant-id`.

| Наш параметр        | Replicate input             |
|---------------------|-----------------------------|
| `face_image_bytes`  | `image` (data URL base64)   |
| `prompt`            | `prompt`                    |
| `negative_prompt`   | `negative_prompt`           |
| `width`, `height`   | `width`, `height`           |
| `n_images`          | `num_outputs` (max 4)       |
| `extra_params.identity_strength` | `identitynet_strength_ratio` |
| `extra_params.adapter_strength`  | `adapter_strength_ratio`     |

## 3. Retry policy

Реализуется в backend (`tasks.py`), НЕ внутри провайдера (провайдер raises typed exception, retry — наверху).

| Условие                      | Действие                                                              |
|------------------------------|-----------------------------------------------------------------------|
| `ImageGenError(retryable=True)` | Retry до 3 раз, экспоненциальный backoff (2s, 5s, 12s)            |
| `ImageGenError(retryable=False)`| Никаких retry, помечаем job.failed, возвращаем кредит              |
| HTTP 429 (rate limit)        | Retry с backoff 30s, 60s, 120s                                       |
| HTTP 5xx                     | retryable=True                                                       |
| NSFW reject от провайдера    | status=nsfw_rejected, возврат кредита, **не** retry                  |
| Timeout 60s от провайдера    | retryable=True (1 raz), потом fail                                   |
| Полученный image не валиден  | retryable=True (1 раз), потом fail                                   |

После 2 fail-ов primary провайдера за один job — auto-switch на fallback провайдера для этого job (в v2; на MVP — просто fail).

## 4. Стоимость

Реализуется внутри провайдера: после успешного вызова провайдер заполняет `cost_usd`.

- fal.ai: per-second pricing. Считаем `cost_per_second_usd × duration_seconds` (есть в API response).
- Replicate: `predict_time × cost_per_second` (отдаётся в metadata).

`cost_usd` сохраняется в `generation_jobs.cost_usd`. Админ-панель агрегирует для дашборда.

## 5. Webhooks (v2)

На MVP — синхронный poll внутри ARQ-таски (job ждёт ответа). Это блокирует worker, но просто.

В v2:
- При создании job передаём webhook URL `https://api.ourdomain/v1/internal/image-gen/callback?provider=fal&secret=...`
- Подписываем callback HMAC от нашего секрета (fal.ai поддерживает).
- Callback кладёт результат в БД и публикует в Redis. Worker не блокируется.

Migration path: добавить в `ImageGenProvider` метод `generate_async(request, callback_url) -> external_id` и отдельный роут `POST /v1/internal/image-gen/callback`.

## 6. Очередь приоритетов

ARQ поддерживает named queues. На MVP — единая queue `default`. В v2:
- `paid_high` — для подписчиков и оплаченных пакетов: 2 worker
- `default` — стандарт: 4 worker
- `free_low` — для free-trial генераций: 1 worker

Выбор queue в `enqueue_job(..., _queue_name=...)` на стороне `POST /v1/generations` после lookup в `user_quota` / `payments`.

## 7. Тестовый режим

При `FAL_API_KEY=""` (пусто) — `FalProvider` отдаёт stub-JPEG (см. [fal.py](../../backend/src/integrations/image_gen/fal.py)). Это позволяет:
- Запускать `docker compose up` без реальных ключей и тестировать end-to-end pipeline.
- В CI запускать integration-тесты без расходов.
- Локально разрабатывать handlers бота без ожидания 60-120 сек на генерацию.

В реальной интеграции stub удаляется.

## 8. Что НЕ делает интерфейс

- Не препроцессит лица (InsightFace alignment, NSFW pre-check) — это отдельный шаг в `tasks.py` ДО вызова провайдера.
- Не делает upscale / face restoration (CodeFormer) — отдельный шаг ПОСЛЕ генерации.
- Не выбирает провайдер автоматически — factory читает env, switching через redeploy.
