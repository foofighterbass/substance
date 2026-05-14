# Provider Comparison — Methodology

> Этот документ описывает **методику** сравнения image-gen провайдеров.
> Сам результат сравнения появится после прогона тест-бенча в отдельной таблице
> `/Users/gladiator/Workdir/DEV/docs/image-gen/benchmark-results.md` (создаст QA).

Дата составления: 2026-05-14
Версия: 0.1 (до первого прогона)

---

## 1. Цель

Выбрать **primary** и **fallback** провайдеров для face-preserving генерации фото
для дейтинг-анкет (RU-аудитория, мужчины 18–45). Решение принимается на основе
живого тестирования, а не маркетинговых заявлений.

Ключевая метрика — **identity preservation** (схожесть лица с референсом).
Реализм, эстетика, цена — вторичны, но тоже учитываются.

---

## 2. Модели-кандидаты

### Сводная таблица (по состоянию на 2026-05-14, цены подтверждены через WebFetch)

| Модель | Провайдер | Endpoint slug | Цена | Время | Заметки |
|---|---|---|---|---|---|
| **InstantID (LCM)** | fal.ai | `fal-ai/instantid/lcm` | per compute-sec (см. ниже) | ~5–10 s | 1 ref image, ControlNet pose/canny/depth |
| **PhotoMaker** | fal.ai | `fal-ai/photomaker` | $0.001/compute-sec | ~7–15 s | до 4 ref images (ZIP), 1024×1024 |
| **PuLID (SDXL)** | fal.ai | `fal-ai/pulid` | per compute-sec | ~3–7 s | tuning-free, multi-ref |
| **PuLID-Flux** | fal.ai | `fal-ai/flux-pulid` | $0.0333/MP | ~10–20 s | работает поверх FLUX; **возможны проблемы с мужскими лицами** (см. §11) |
| **FLUX.1 Kontext [pro]** | fal.ai | `fal-ai/flux-pro/kontext` | $0.04 / image | ~8–15 s | image-edit, не identity-customization. Использовать для restyling уже сгенерированных |
| **InstantID** | Replicate | `zsxkib/instant-id` | ~$0.019 / run (L40S, ~20 s) | ~20 s | Apache 2.0; InsightFace lic. ограничен (см. §11) |
| **PhotoMaker** | Replicate | `tencentarc/photomaker` | ~$0.0067 / run (L40S, ~7 s) | ~7 s | стабильный, давний модель |
| **PuLID (SDXL)** | Replicate | `zsxkib/pulid` | ~$0.0021 / run (L40S, ~3 s) | ~3 s | дёшево, классический PuLID |
| **PuLID-Flux** | Replicate | `zsxkib/flux-pulid` (он же `bytedance/flux-pulid`) | ~$0.024 / run (A100 80GB, ~18 s) | ~18 s | **disclaimer: «may not work as well for some male faces»** |
| **IP-Adapter FaceID (SDXL)** | Replicate | `lucataco/ip_adapter-sdxl-face` | ~$0.011 / run (L40S, ~12 s) | ~12 s | flexible adapter, базовое face-conditioning |

> Цены и время — точечные замеры с публичных страниц моделей; для устойчивых
> оценок используем p50/p95 по 100 прогонам в §6.

### fal.ai GPU-pricing (per-second, для compute-sec-моделей)

| GPU | VRAM | Цена |
|---|---|---|
| A100 | 40 GB | $0.0003/s |
| H100 | 80 GB | $0.0005/s |
| H200 | 141 GB | $0.0006/s |

При компьюте-секунд-биллинге **типовая стоимость 1 фото** = `runtime × rate × (1 + cold-start-multiplier)`.
Для PhotoMaker (50 шагов, 1024², ~10 s на A100) ≈ **$0.003/img**.

### Replicate GPU-pricing (per-second)

| GPU | Цена |
|---|---|
| T4 | $0.000225/s ($0.81/hr) |
| L40S | $0.000975/s ($3.51/hr) |
| A100 80 GB | $0.001400/s ($5.04/hr) |
| H100 | $0.001525/s ($5.49/hr) |

---

## 3. Что **не** тестим (и почему)

- **Self-hosted ComfyUI** — не имеет смысла на MVP (см. CLAUDE.md «Принципы»).
- **Nano Banana / Imagen / GPT-Image** — нет настоящего identity-preservation, лицо «плывёт».
- **Easel Advanced Face Swap (fal-ai)** — deprecated по состоянию на 2026-05.
- **DreamBooth / LoRA training** — требует 10–30 мин обучения на пользователя,
  ломает UX («сгенерируй за минуту»). Возможно вернёмся к идее для PRO-тарифа.

---

## 4. Тест-кейсы — мужские лица

Закупаем 10 лицензированных стоковых референсов (Adobe Stock / Unsplash+),
по 3–5 фото на каждое лицо (разные ракурсы, освещение), **без сглаживания
ретушью** и **без сильного бокэ**.

| ID | Архетип | Этничность | Возраст | Особенности |
|---|---|---|---|---|
| `face-01` | Asian-young | Восточно-азиатская | 22–27 | гладкая кожа, тёмные волосы |
| `face-02` | Slavic-young-bearded | Славянская | 25–30 | короткая борода, голубые глаза |
| `face-03` | Caucasian-mid | Кавказская (груз./арм.) | 30–35 | густая щетина, тёмные волосы |
| `face-04` | Slavic-mature | Славянская | 38–45 | морщины, седина в висках |
| `face-05` | Glasses | Любая | 28–35 | роговые очки full-frame |
| `face-06` | Tattoos-visible | Любая | 25–32 | татуировки на шее/предплечьях |
| `face-07` | Bald | Любая | 30–40 | полностью лысая голова |
| `face-08` | Long-hair | Славянская | 24–30 | волосы до плеч, без бороды |
| `face-09` | Overweight | Любая | 30–40 | нестандартное телосложение |
| `face-10` | Asymmetric | Любая | 25–35 | заметная асимметрия (нос/челюсть) |

**Почему именно эти кейсы:**
- Asian & Caucasian — модели часто «славянизируют» лица под западные данные.
- Очки/борода/татуировки — face-detection нередко зажёвывает эти признаки.
- Лысина и длинные волосы — крайние края распределения волосяного покрова.
- Asymmetric — индикатор честного preservation против «среднестатистического красавца».

**Что НЕ тестим в первом раунде:** хиджаб, грим, маски, дети, подростки.

---

## 5. Тест-кейсы — стили / сценарии в кадре

Привязаны к таблице `image_style` из `/Users/gladiator/Workdir/DEV/docs/research/successful-male-profiles-ru.md`
(**TODO**: документ ещё не создан; ниже — гипотетические архетипы. После публикации research-документа
синхронизировать названия).

| ID | Стиль | Описание | Зачем тестим |
|---|---|---|---|
| `style-01` | Casual outdoor | Прогулка по городу, golden hour, denim jacket | Базовый «нормальный парень» |
| `style-02` | Active lifestyle | Спортзал / трекинг / велосипед, daylight | Демонстрация vitality |
| `style-03` | Business casual | Лофт-офис, рубашка, soft window light | Сигнал «состоявшийся» |
| `style-04` | Cafe / studio portrait | Сидит в кафе, тёплый свет, espresso в руке | Близкий портрет для аватарки |
| `style-05` | Travel | Море/горы/набережная, мягкий контровой свет | Сигнал «активный», «путешествует» |

Каждый face × каждый style = **50 prompt-комбинаций**. Прогон по 3 вариации
на комбинацию = **150 изображений на одну модель**. При 10 моделях = **1500
изображений**. Бюджет на бенч ≈ $30–60 (см. §10).

---

## 6. Метрики качества

### 6.1. Identity preservation (1–5, основная)

Слепая оценка людьми (см. §8). Шкала:
- **5** — невозможно отличить, что фото сгенерировано (тот же человек)
- **4** — похож, но друг/коллега заметит лёгкое отличие
- **3** — узнаваем, но «брат-близнец»
- **2** — общие черты сохранены, но это другой человек
- **1** — не похож

### 6.2. Реализм (1–5)

- **5** — фотография
- **4** — фотореалистично, но 1 артефакт при внимательном взгляде (зрачки/уши/руки)
- **3** — «AI-look», но не палится в превью
- **2** — палится в превью (пластиковая кожа, oversmooth)
- **1** — карикатура / иллюстрация

### 6.3. AI-артефакты (бинарно: yes/no, по зонам)

Считаем количество кадров с артефактами по зонам:
- лицо (асимметрия, морфинг)
- глаза (зрачки, отражения)
- руки (пальцы)
- украшения / одежда (швы, логотипы)
- фон (геометрия, текст)

### 6.4. Композиция (1–5)

- **5** — кадрирование, ракурс, поза работают на нарратив архетипа
- **3** — нейтрально, не мешает
- **1** — обрезано/корявое/неестественная поза

### 6.5. Производные метрики

- **Cost per usable image** = `total_cost / count(score_id >= 4 AND score_real >= 4 AND artifacts==no)`
- **p50 / p95 latency** (включая cold start)
- **Refusal rate** (NSFW / safety filter false positives на безобидных промптах)

---

## 7. Автоматические метрики (предварительный фильтр)

Перед слепой оценкой пропускаем через автоматику, отсеиваем явно негодное:

1. **Face detection sanity** — InsightFace `buffalo_l` находит ровно 1 лицо? Если 0 или >1 — fail.
2. **ArcFace cosine similarity** — `arcface(generated, reference) >= 0.45` (threshold подобрать на калибровке). Меньше — отбраковка до слепой оценки.
3. **CLIP-IQA** для общей фотореалистичности — score >= 0.5.
4. **NSFW classifier** (NudeNet / Replicate `cjwbw/nsfw-detection`) — на случай ложных срабатываний в обе стороны.

> ArcFace cosine сильно коррелирует с человеческим identity-score, но **не заменяет
> его**: на бородатых/в очках он недооценивает схожесть. Поэтому используем как
> фильтр, не как финал.

---

## 8. Протокол двойной слепой оценки

### 8.1. Состав жюри

Минимум **3 оценщика**, не вовлечённых в разработку:
- 1 фотограф (профессиональный взгляд на реализм / композицию)
- 1 представитель ЦА (мужчина 25–35, юзер дейтинг-приложений)
- 1 нейтральный (UX-исследователь или коллега из смежной команды)

### 8.2. Подача материалов

- Файлы перенумерованы через UUID, имя модели и провайдер удалены из метаданных.
- Эвалюатор видит **референс-сет** (3–5 исходных фото) и **одно сгенерированное** рядом.
- Порядок изображений рандомизирован между оценщиками.
- Один и тот же образец вставляется дважды (calibration), чтобы измерить intra-rater consistency.

### 8.3. Форма оценки

Google Form / Tally:
- 4 шкалы по §6 (Likert 1–5 + чекбоксы артефактов)
- Свободное поле «что бросилось в глаза» (опционально, для качественных инсайтов)

### 8.4. Сведение

- Финальный score = median по оценщикам (не average — устойчивее к выбросам).
- Inter-rater agreement: Krippendorff's α >= 0.6 — иначе пересматриваем рубрику.

---

## 9. Технический протокол прогона

1. **Фиксируем seeds** — для каждой `(face, style)` комбинации seed-set = `[42, 1337, 9001]`. Тот же seed применяется ко всем моделям (где принимают).
2. **Идентичные промпты** — берём из `prompt-templates.md`, не правим под конкретную модель.
3. **Параметры по умолчанию** — НЕ тюним. Тестируем «из коробки» — реалистичный сценарий для MVP.
4. **Cold start measurement** — для каждого endpoint первые 5 запросов после 10-минутного простоя считаем как cold, дальше hot.
5. **Параллелизация** — `asyncio.gather` пачками по 4 (чтобы не упереться в rate-limit).
6. **Хранение** — все артефакты в S3 (MinIO для дева) под ключом `bench/{run_id}/{provider}/{model}/{face}/{style}/{seed}.png` + sidecar `.json` с метаданными запроса (latency, cost, request_id).

---

## 10. Бюджет бенча

| Модель | $/img (оценка) | × 150 img | Итого |
|---|---|---|---|
| fal PhotoMaker | $0.003 | | $0.45 |
| fal InstantID/LCM | $0.005 | | $0.75 |
| fal PuLID | $0.003 | | $0.45 |
| fal PuLID-Flux | $0.033 (1 MP) | | $4.95 |
| fal FLUX Kontext | $0.04 | | $6.00 |
| Replicate InstantID | $0.019 | | $2.85 |
| Replicate PhotoMaker | $0.0067 | | $1.00 |
| Replicate PuLID | $0.0021 | | $0.32 |
| Replicate PuLID-Flux | $0.024 | | $3.60 |
| Replicate IP-Adapter FaceID | $0.011 | | $1.65 |
| **Итого (10 моделей × 150 img)** | | | **≈ $22** |

Запас на повторы и калибровку — ×2.5 = **бюджет $55**.

---

## 11. Юридические / этические риски

1. **InsightFace license.** InstantID (как у Replicate, так и в fal) использует InsightFace для извлечения face embedding. Лицензия InsightFace — non-commercial. Это **блокер для прод-использования InstantID на коммерческом продукте**. Уточнить через [privacy-security-reviewer]. Альтернативы: PhotoMaker, PuLID (используют другие encoders).
2. **«Male faces may not work»** — discplaimer на странице `zsxkib/flux-pulid`. Прямо в нашей ЦА. Проверять с особым вниманием, не выбирать как primary без подтверждения.
3. **Биометрические данные.** Реф-фото = особая категория ПД (152-ФЗ ст. 11, GDPR Art. 9). Согласие — отдельной галочкой, ретеншн ≤ 24 часов (см. AGENTS.md §2). На бенче используем **стоковые лицензированные фото**, не реальных пользователей.
4. **NSFW filtering.** fal и Replicate имеют свои фильтры — иногда срабатывают на безобидные промпты («shirtless» в beach-сценарии). Замеряем refusal-rate как отдельную метрику.

---

## 12. Шкала принятия решения

После прогона строим таблицу:

| Модель | id-score (median) | realism | usable% | $/usable-img | p95 latency | refusal% |
|---|---|---|---|---|---|---|

Победитель — модель с **максимальным `usable% × id_score`** при `$/usable-img <= $0.05`.

Если разрыв между лидером и №2 меньше 10% — берём более дешёвую как primary,
дорогую как fallback (или PRO-тариф).

---

## 13. Что после бенча

1. Опубликовать `benchmark-results.md` с сырыми оценками и сводной таблицей.
2. Обновить `integration-spec.md` секцию `provider_priority`.
3. Передать `backend-engineer` зафиксированный shortlist (1 primary + 1 fallback + 1 experimental).
4. Передать `profile-copywriter` короткий отчёт: какие prompt-формулировки сработали, какие нет.

---

## Источники (verified 2026-05-14)

- [fal.ai PhotoMaker](https://fal.ai/models/fal-ai/photomaker)
- [fal.ai PuLID](https://fal.ai/models/fal-ai/pulid)
- [fal.ai PuLID-Flux](https://fal.ai/models/fal-ai/flux-pulid)
- [fal.ai FLUX Kontext](https://fal.ai/models/fal-ai/flux-pro/kontext)
- [fal.ai InstantID LCM](https://fal.ai/models/fal-ai/instantid/lcm/api)
- [fal.ai pricing](https://fal.ai/pricing)
- [fal.ai queue & webhooks](https://fal.ai/docs/model-apis/model-endpoints/queue)
- [Replicate InstantID (zsxkib)](https://replicate.com/zsxkib/instant-id)
- [Replicate PhotoMaker (tencentarc)](https://replicate.com/tencentarc/photomaker)
- [Replicate PuLID (zsxkib)](https://replicate.com/zsxkib/pulid)
- [Replicate PuLID-Flux (zsxkib/bytedance)](https://replicate.com/zsxkib/flux-pulid)
- [Replicate IP-Adapter FaceID](https://replicate.com/lucataco/ip_adapter-sdxl-face)
- [Replicate pricing](https://replicate.com/pricing)
- [Replicate webhook verification](https://replicate.com/docs/topics/webhooks/verify-webhook)
