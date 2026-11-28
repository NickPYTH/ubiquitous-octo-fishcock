# Схема проверки GAP (ФСТЭК № 117)

Кратко: **документ → факты → правила → вердикты**. LLM только в серой зоне.

## Поток

1. **Индексация** — файл режется на чанки, считаются эмбеддинги, пишутся в Postgres.
2. **Факты** — из текста документа по `fact_schema` профиля (spaCy EntityRuler → при необходимости LLM).
3. **Early-exit** — нет ИБ-сигналов (`ib_signal`) → сразу GAP/N/A без полного прогона.
4. **Правила** — требования из JSON-профиля сопоставляются с фактами → FULFILLED / GAP / N/A.
5. **Серая зона** — hybrid-поиск фрагментов + LLM classify (FULFILLED / PARTIAL / GAP).

Статусы: `FULFILLED` · `PARTIAL` · `GAP` · `N/A`.

Профиль (требования, схемы фактов, промпты) — **данные в JSON**, не хардкод в Python.

## Стек

| Слой | Технологии |
| --- | --- |
| API / оркестрация | Django, Django Ninja, Celery |
| Парсинг документов | Docling (serve / lib + OCR) |
| Эмбеддинги / rerank | TEI (pgvector + tsvector, RRF) |
| Факты | spaCy, LLM (OpenAI-совместимый API) |
| Хранение | Postgres (pgvector), MinIO, Redis, RabbitMQ |
