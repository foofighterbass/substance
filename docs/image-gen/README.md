# Image-gen documentation

Документация по генерации фото для дейтинг-анкет.

| Файл | Что внутри |
|---|---|
| [provider-comparison.md](provider-comparison.md) | Метод сравнения fal.ai vs Replicate на тесте: список моделей-кандидатов, тест-набор лиц, evaluation rubric. **Сам тест не запущен** — провести до коммита первого Dockerfile в прод. |
| [prompt-templates.md](prompt-templates.md) | Готовые промпт-шаблоны по 5 архетипам (студент, корпоративный, спортсмен, креативщик, селф-мейд). Используются в `tasks.py` для сборки `GenerationRequest.prompt`. |
| [integration-spec.md](integration-spec.md) | Контракт между backend и провайдером: `ImageGenProvider` API, mapping параметров, retry policy, стоимость. |

## TL;DR рекомендация

1. **Primary**: fal.ai PuLID-FLUX (`fal-ai/pulid`). Лучший identity preservation + photorealism, $0.025-0.04/img, fast cold starts.
2. **Fallback** (v2): Replicate InstantID (`zsxkib/instant-id`). Дешевле, но медленнее.
3. **Switching**: через env `IMAGE_GEN_PRIMARY=fal|replicate`. На MVP — только fal.
4. **Test mode**: при пустом `FAL_API_KEY` адаптер отдаёт stub-JPEG. Удобно для CI и локальной разработки.

## TODO до production-релиза

- [ ] Провести реальный тест 8-10 лиц × 5 стилей × 2 провайдера по rubric из `provider-comparison.md`. Зафиксировать результаты в этом же файле.
- [ ] Удалить stub-path из `fal.py` и `replicate.py`, реализовать реальные клиенты по `integration-spec.md`.
- [ ] Добавить InsightFace pre-processing (alignment) перед вызовом провайдера.
- [ ] Добавить identity similarity score (cosine similarity face embeddings) для auto-rejection плохих результатов.
- [ ] Подключить NSFW filter (pre + post).
