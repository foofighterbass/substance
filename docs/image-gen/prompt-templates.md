# Prompt Templates — Male Dating Profile

> Шаблоны промптов для face-preserving генерации фото мужчин для дейтинг-анкет.
> Формат: **subject → composition → lighting → style → quality → negatives**
> (структурированный, не плоский текст — большинство SDXL/FLUX моделей лучше едят разделители).

**TODO**: Архетипы должны быть синхронизированы с
`/Users/gladiator/Workdir/DEV/docs/research/successful-male-profiles-ru.md` —
этот документ ещё не написан `market-researcher`-ом. Ниже использованы
**гипотетические архетипы** на основе общеизвестных паттернов RU-сегмента
(Tinder/Mamba/Twinby data 2024–25). После публикации research-документа —
синхронизировать названия и пропорции.

---

## 0. Переменные шаблона

Слоты, которые backend подставляет на основе профиля пользователя:

| Slot | Тип | Пример | Источник |
|---|---|---|---|
| `{age_bracket}` | enum | `early 20s`, `late 20s`, `mid 30s`, `early 40s` | profile.age |
| `{ethnicity}` | enum | `slavic`, `east-asian`, `caucasian`, `central-asian`, `mixed` | profile.ethnicity_self_id (опц.) |
| `{body_type}` | enum | `slim`, `athletic`, `average`, `stocky`, `broad` | profile.body_type |
| `{hair_descriptor}` | string | `short dark hair`, `bald`, `long brown hair`, `shaved sides` | derived from ref-face |
| `{facial_hair}` | string | `clean-shaven`, `short stubble`, `full beard`, `goatee` | derived |
| `{city_context}` | string | `Moscow river embankment`, `St. Petersburg courtyard`, `Sochi promenade` | profile.city or default |
| `{season}` | enum | `late summer`, `early autumn`, `winter`, `spring` | derived from generation date |

Negative prompt — общий, ниже выделен отдельным блоком, подмешивается ко всем шаблонам.

---

## 1. Универсальный negative prompt

Используется для **всех** архетипов. Хранить как constant в коде, не дублировать.

```
deformed, disfigured, asymmetric face, mutated hands, extra fingers, missing
fingers, fused fingers, malformed limbs, extra limbs, extra arms, bad anatomy,
plastic skin, oversmoothed skin, waxy skin, airbrushed, blurry face, low-res
face, double face, two heads, watermark, logo, signature, text, caption,
deepfried jpeg artifacts, cartoon, anime, 3d render, cgi, doll, mannequin,
uncanny valley, dead eyes, cross-eyed, lazy eye, asymmetric pupils, heterochromia
unless reference, extra teeth, weird teeth, lipstick on man, makeup on man,
feminine features, glamour shot, beauty filter, instagram filter, oversaturated,
HDR halo, vignette overdone, harsh shadow on face, sun glare on face, low quality,
worst quality, jpeg compression
```

> Не нужно дублировать `male`/`man` в negative — на положительной стороне это уже субъект.
> `feminine features` оставляем — face-preserving модели иногда «мягчают» черты.

---

## 2. Quality block (общий для всех)

Подмешивается в конец positive prompt:

```
photorealistic, shot on Sony A7 IV, sharp focus on eyes, natural skin texture
with visible pores, cinematic color grading, 4k, high detail, candid moment
```

---

## 3. Архетипы

Каждый архетип = **5 prompt-шаблонов** (= 5 фото в финальной выдаче пользователю).
Ставим `num_outputs=3` в API → итого **15 кандидатов на архетип**, UX отбирает топ-5.

### Архетип A. «Casual urban» — базовый, безопасный (40% всех генераций)

**Целевая аудитория:** все ЦА, mainstream дейтинг.

#### A.1 — Прогулка по городу, golden hour

```
SUBJECT: a {age_bracket} {ethnicity} man, {body_type} build, {hair_descriptor},
{facial_hair}, wearing dark indigo selvedge denim jacket over a charcoal merino
tee, dark slim jeans, white leather sneakers, walking casually
COMPOSITION: 3/4 body shot, slight low angle, 50mm equivalent, shallow depth of
field (f/2.0), subject occupies 60% of frame, leading lines from architecture
LIGHTING: golden hour warm side light from camera-left, soft rim light from
behind, no harsh shadows on face
SCENE: {city_context} in {season}, late afternoon, soft urban bokeh of cafes
and trees in background
EXPRESSION: relaxed half-smile, looking slightly off-camera as if mid-thought
QUALITY: photorealistic, shot on Sony A7 IV, sharp focus on eyes, natural skin
texture with visible pores, cinematic color grading, 4k, candid moment
```

LoRA/refs: none.
Variations: **3**.

#### A.2 — Сидит в кафе, тёплый портрет

```
SUBJECT: a {age_bracket} {ethnicity} man, {body_type}, {hair_descriptor},
{facial_hair}, wearing a soft oatmeal crewneck sweater over a white tee, leaning
forward, one hand wrapped around a flat-white cup
COMPOSITION: head-and-shoulders, eye-level, 85mm lens compression, shallow DOF,
subject slightly off-center (rule of thirds)
LIGHTING: large window soft daylight from camera-right, warm bounce from wooden
interior, gentle catchlights in eyes
SCENE: minimalist scandinavian-style cafe, wooden table, a book and a small
ceramic vase out of focus in background
EXPRESSION: genuine soft smile, eyes warm and slightly squinted, looking
directly at camera
QUALITY: photorealistic, 85mm portrait lens, sharp focus on eyes, natural skin
texture, slight grain, magazine editorial feel
```

Variations: **3**.

#### A.3 — Bookstore / library nook

```
SUBJECT: a {age_bracket} {ethnicity} man, {body_type}, {hair_descriptor},
{facial_hair}, wearing earthy olive button-down with rolled sleeves, brown
leather watch strap visible, holding an open hardcover book
COMPOSITION: half-body, slight high angle from book perspective, 35mm wide,
environmental portrait, subject anchored on left third
LIGHTING: warm tungsten library light from above, contrast between lit face
and dimmer surroundings
SCENE: independent bookstore with vertical shelves of books receding into
soft focus
EXPRESSION: pensive, half-glance up from page at camera, faint smile
QUALITY: photorealistic, 35mm wide environmental portrait, film-like color
```

Variations: **2** (нишевой — меньше кандидатов).

#### A.4 — Vinyl/record store

```
SUBJECT: a {age_bracket} {ethnicity} man, {body_type}, {hair_descriptor},
{facial_hair}, wearing a band tee and a thrifted corduroy overshirt, fingers
flipping through vinyl records
COMPOSITION: chest-up, slight high angle, 40mm, hands in frame
LIGHTING: warm shop neon-tinged backlight, soft fill from camera-left
SCENE: record store, wooden bins of vinyl, posters slightly out of focus
EXPRESSION: focused but relaxed, faint smile, eyes on records, head turning
toward camera as if just noticed
QUALITY: photorealistic, candid, slight film grain, kodak-portra color
```

Variations: **2**.

#### A.5 — Embankment / waterfront walk

```
SUBJECT: a {age_bracket} {ethnicity} man, {body_type}, {hair_descriptor},
{facial_hair}, wearing a dark technical shell jacket over a hoodie, hands in
pockets, walking
COMPOSITION: full body 3/4, dynamic stride mid-step, 35mm, environmental
LIGHTING: overcast diffused light, cool blue tones in shadows, subtle warm
sodium streetlights starting to glow
SCENE: river embankment in {city_context}, granite parapet, bridge with
lights in soft background bokeh
EXPRESSION: looking toward the river then turning to camera with slight
asymmetric smirk
QUALITY: photorealistic, cinematic, ARRI Alexa color, sharp focus on face
```

Variations: **2**.

---

### Архетип B. «Active lifestyle» — vitality сигнал (20%)

**Целевая аудитория:** женщины 24–35, ищут «спортивного, но не качка».
**Важно:** избегать gym-bro эстетики (vests, обнажённый торс), это снижает
match-rate для русской ЦА (ранние данные).

#### B.1 — Утренняя пробежка в парке

```
SUBJECT: a {age_bracket} {ethnicity} man, {body_type}, {hair_descriptor},
{facial_hair}, wearing a graphite technical running jacket and black shorts,
neutral running shoes, mid-stride
COMPOSITION: 3/4 body, tracking side angle, motion blur in legs only, 70mm,
subject sharp
LIGHTING: cool early-morning daylight, low sun rim-lighting hair and shoulders
SCENE: park gravel path with autumn trees in {season}, mist in background
EXPRESSION: focused, slight smile of someone enjoying the run, not strained
QUALITY: photorealistic, sports editorial style, motion crispness
```

Variations: **3**.

#### B.2 — Велосипед в городском контексте

```
SUBJECT: a {age_bracket} {ethnicity} man, {body_type}, {hair_descriptor},
{facial_hair}, wearing a heather grey hoodie and dark jeans, leaning against
a matte-black gravel bike
COMPOSITION: half-body, low 3/4 angle, 50mm, bike framing the lower third
LIGHTING: late afternoon warm side light, soft urban shadow
SCENE: cobblestone courtyard in {city_context}, brick wall texture in
background
EXPRESSION: relaxed half-smile, helmet held in left hand
QUALITY: photorealistic, lifestyle editorial
```

Variations: **2**.

#### B.3 — Trekking / горы

```
SUBJECT: a {age_bracket} {ethnicity} man, {body_type}, {hair_descriptor},
{facial_hair}, wearing a technical fleece pullover (forest green), small
daypack straps visible on shoulders
COMPOSITION: chest-up, slight low angle, 50mm, mountains in background
LIGHTING: high-altitude cool daylight, slight warm rim from low sun, no
harsh midday shadow
SCENE: ridge trail with rolling hills in soft focus, no other people
EXPRESSION: calm, looking past camera into the distance, then a slight smile
QUALITY: photorealistic, outdoor magazine style, natural color
```

Variations: **2**.

> **Sensitive:** не указываем точную локацию — генерация Эльбруса / Алтая
> вызывает риск «сгенерированной поездки» (анкета должна оставаться правдивой).
> Сценарий годится только для пользователей, которые подтвердили «trekking» в hobbies.

---

### Архетип C. «Quietly successful» — мягкий статус-сигнал (15%)

**Целевая аудитория:** ЦА 28+, ищут стабильность. Не «понты» — «спокойная уверенность».

#### C.1 — Loft / office casual

```
SUBJECT: a {age_bracket} {ethnicity} man, {body_type}, {hair_descriptor},
{facial_hair}, wearing a navy oxford shirt with sleeves rolled to forearms,
no tie, subtle stainless steel watch, leaning on a wooden desk
COMPOSITION: half-body, 50mm, slight high angle, subject right-third
LIGHTING: large industrial window soft daylight from left, warm bounce from
brick wall, gentle catchlights
SCENE: loft office with exposed brick, large monstera plant, laptop just out
of focus in background
EXPRESSION: warm professional smile, eye contact, hand resting casually on desk
QUALITY: photorealistic, editorial business portrait, sharp focus on eyes
```

Variations: **3**.

#### C.2 — Driving / passenger seat candid

```
SUBJECT: a {age_bracket} {ethnicity} man, {body_type}, {hair_descriptor},
{facial_hair}, wearing a charcoal cashmere sweater, hands relaxed on a wooden
steering wheel
COMPOSITION: shoulders-up profile turning to camera, 35mm, slight side angle
LIGHTING: warm sunset through windshield, dappled shadow from passing trees
SCENE: clean interior of a non-flashy modern car (no visible logo/badge),
golden hour landscape blurred outside
EXPRESSION: glancing at camera with a small genuine smile
QUALITY: photorealistic, cinematic, sharp on eyes
```

Variations: **2**.

> **Negative add for C.2:** `flashy car, supercar, lamborghini, ferrari, gold
> chain, expensive watch logos, brand logos`.
> Скрытый статус ≠ показной.

---

### Архетип D. «Creative / depth» — для интеллектуальной аудитории (15%)

**Целевая аудитория:** ЦА с высшим образованием, ценят нарратив.

#### D.1 — Studio / atelier

```
SUBJECT: a {age_bracket} {ethnicity} man, {body_type}, {hair_descriptor},
{facial_hair}, wearing a worn black tee under an unbuttoned heavy denim shirt,
paint smudge on forearm
COMPOSITION: half-body, 50mm, environmental portrait, subject at left third
LIGHTING: north-facing window cool soft daylight, no direct sun
SCENE: artist studio with canvas, brushes in jars, art books stacked, all
slightly defocused
EXPRESSION: thoughtful, looking at something off-frame, then turning to camera
with subtle smile
QUALITY: photorealistic, editorial, sharp on face
```

Variations: **3**.

#### D.2 — Музыкальная репетиция / гитара

```
SUBJECT: a {age_bracket} {ethnicity} man, {body_type}, {hair_descriptor},
{facial_hair}, wearing a heather grey long-sleeve henley, holding an acoustic
guitar, sitting on a wooden chair
COMPOSITION: 3/4 body, slight low angle, 50mm, environmental
LIGHTING: warm practice-room lamp, soft fill, slight grain
SCENE: lived-in room with vinyl records, plants, soft warm tones
EXPRESSION: relaxed, fingers on fretboard, half-smile toward camera
QUALITY: photorealistic, candid editorial
```

Variations: **2**.

---

### Архетип E. «Travel / adventure» — для статуса «открыт миру» (10%)

#### E.1 — Sea promenade

```
SUBJECT: a {age_bracket} {ethnicity} man, {body_type}, {hair_descriptor},
{facial_hair}, wearing a linen henley in sand color, lightweight chinos, hands
in pockets
COMPOSITION: 3/4 body, low angle, 35mm, environmental
LIGHTING: late afternoon warm side light, soft sea backscatter
SCENE: stone promenade by the sea (Black Sea / Mediterranean style, not
identifiable), palm tree silhouette in deep background
EXPRESSION: relaxed, wind in hair, half-smile while looking toward horizon
then to camera
QUALITY: photorealistic, travel-editorial, slight Kodak Ektar color
```

Variations: **3**.

#### E.2 — Mountain pass viewpoint

См. B.3 — повтор с акцентом на «прибыл», а не «движется».

Variations: **2**.

---

## 4. Композиционные правила (cross-archetype)

- **Фокусное расстояние:** 35mm для environmental, 50mm для half-body, 85mm для close-up. **Не** просить «portrait lens» без числа — модель выбирает рандомно.
- **DOF:** для дейтинг-фото shallow DOF работает в 80% случаев. Исключение — travel-сцены, где «куда поехал» важнее лица.
- **Камера-уровень:** never «overhead selfie» — снижает воспринимаемый статус. Eye-level или slight low angle (+3% rated attractiveness в стоковых A/B исследованиях).
- **Кадрирование лица:** лицо занимает **20–40% площади кадра**. Меньше — лица не видно, больше — превращается в селфи.
- **Поза:** руки в кадре всегда (не «руки за спиной» — модель может зажевать пальцы вне видимой зоны).
- **Взгляд:** 60% кадров — в камеру, 40% — off-camera. Чистый микс работает лучше монотонного.

---

## 5. Освещение (cross-archetype)

| Тип | Когда использовать | Риск |
|---|---|---|
| **Golden hour** | A.1, A.5, E.1 — «нормальный парень» | банально, но безопасно |
| **Overcast / diffused** | A.5, B.3 — нейтральный реализм | может быть скучно |
| **Window soft daylight** | A.2, C.1, D.1 — портреты | сильно зависит от ракурса в промпте |
| **Warm tungsten interior** | A.3, D.2 — тёплый «уютный» | модель может пере-сатурировать |
| **Cool morning** | B.1, B.3 — спорт | редкий, но цепляющий |

**Не использовать в MVP:** harsh midday sun, hard flash, neon-club lighting,
silhouettes (лицо не читается → ломает identity preservation).

---

## 6. Гардероб (cross-archetype)

**Правила:**
- Тёмные нейтральные базы (charcoal, navy, olive, sand, oatmeal). Яркое — только акцент.
- Никаких заметных брендов / логотипов на одежде (модель отрисует кривой logo).
- Натуральные ткани в названиях: `merino`, `cashmere`, `linen`, `denim`, `wool` — модель этому учится у fashion-датасетов и рендерит качественнее.
- Часы — `subtle stainless steel watch`. **Не** «Rolex», «AP» (рендерится коряво + кричит «понты»).
- Очки — добавлять только если есть в референсе (модель плохо синтезирует очки на лицо «с нуля», ломается оправа).

---

## 7. Фон

| Архетип | Background guideline |
|---|---|
| A | реальный город, soft bokeh, без узнаваемых достопримечательностей (Кремль, Эйфелева — деанонимизирует и снижает «честность» анкеты) |
| B | природа, без людей, без узнаваемой геолокации |
| C | минималистичный интерьер, без брендов, без распознаваемых компаний |
| D | мастерская / комната — узнаваемых лиц/постеров знаменитостей нет |
| E | море / горы — обобщённый ландшафт |

---

## 8. Ожидаемое количество вариаций (итого)

| Архетип | Шаблонов | Variations/шаблон | Кандидатов | UX-отбор |
|---|---|---|---|---|
| A | 5 | 2–3 | 12 | top-3 |
| B | 3 | 2–3 | 7 | top-2 |
| C | 2 | 2–3 | 5 | top-1 |
| D | 2 | 2–3 | 5 | top-1 |
| E | 2 | 2–3 | 5 | top-1 |
| **Итого на пользователя** | | | **34 кандидата** | **8 финальных фото** |

При $0.005 / image (PhotoMaker на fal) = **$0.17 на пользователя** на генерацию.
+ retries, + dvar-cost = ~$0.25–0.35 в реальности.

---

## 9. Mapping слотов на пол моделей

Для face-preserving моделей реальный пол берётся **из реф-фото**, но в промпте
явно указываем `man` — модели иначе склонны «феминизировать» (особенно PhotoMaker,
если стрижка длинная). Поэтому в SUBJECT всегда `a {age_bracket} ... man`,
а не нейтральное `person`.

---

## 10. Что НЕ генерируем (даже по запросу пользователя)

- Спортзал с обнажённым торсом / голым прессом (низкий match-rate в RU, не показывает доход)
- С детьми / питомцами других людей (etically мутно)
- С животными exotic / wild (тигр, питон — кричат «компенсация»)
- С оружием / в военной форме (платформы баннят)
- В машине премиум-сегмента с видимым логотипом (см. C.2 negative)
- С друзьями (модель не сохранит лица друзей, faked composition)

---

## 11. TODO после публикации research-документа

- [ ] Сверить названия архетипов A–E с фактическими из research
- [ ] Уточнить процентное распределение архетипов (сейчас угадано по соотношению Tinder-аналитики)
- [ ] Добавить promoter quotes (фразы реальных match-reviewers) в комментарии к шаблонам
- [ ] Добавить архетип «family-oriented» (с домашним питомцем, +5 матчей по западным данным) если research подтвердит
