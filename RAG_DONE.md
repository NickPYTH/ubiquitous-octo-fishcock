# Что сделано: RAG / аудит по 117 ФСТЭК

Краткий итог работ по плану `RAGPLAN.md`.

## Инфраструктура

- Postgres заменён на `pgvector/pgvector:pg16` (векторы в БД).
- В `docker-compose.yml` добавлен сервис `embeddings` (TEI CPU):
  - активна модель `BAAI/bge-small-en-v1.5`;
  - `BAAI/bge-m3` закомментирован с подписью `На серваке легку`;
  - кэш модели в volume `embeddings_cache`, порт с хоста `127.0.0.1:8081`.
- `app` / `app_celery` зависят от `embeddings`.
- В `.env.example` — блок LLM, embeddings, RAG.

## Приложение `apps/rag`

| Часть | Назначение |
| --- | --- |
| `models` | `Document` (reference/target), `Chunk` + pgvector 384 + HNSW, `Analysis` |
| `embeddings.py` | HTTP → `POST {EMBEDDINGS_URL}/embed` |
| `chunking.py` | PDF/DOCX → текст → чанки; при битой кириллице — OCR (EasyOCR) |
| `pipeline.py` | сохранение файла, чанки, эмбеддинги, bulk в БД |
| `pgsearch.py` | поиск `search_chunks(query, document_id)`, `active_reference()` |
| `llm.py` | один OpenAI-compatible клиент (DeepSeek / Ollama через `.env`) |
| `analyze.py` | gap-analysis: эталон → pgsearch по target → LLM → report JSON |
| `api.py` | эндпоинты под JWT |
| `tasks.py` | Celery: pipeline и analyze |

### API

- `POST /api/rag/reference` — загрузка эталона (117), индексация в фоне
- `POST /api/rag/analyze` — документ ИС + запуск анализа
- `GET /api/rag/documents` — список
- `GET /api/rag/analyze/{id}` — статус и отчёт

Роутер: `/api/rag`, приложение в `INSTALLED_APPS`.

## LLM

Переключение без смены кода — только `.env`:

```env
LLM_BASE_URL=https://api.deepseek.com   # или http://ollama:11434/v1
LLM_API_KEY=...
LLM_MODEL=deepseek-chat
EMBEDDINGS_URL=http://embeddings:80
```

## Проверка на приказе 117

Файл: `_     11  2025 . N 117.pdf`

- Обычный extract текста даёт битую кодировку шрифтов (`cyr_ratio ≈ 0.01`).
- Добавлен fallback: если кириллицы мало → OCR через EasyOCR (`ru`+`en`).
- Прогон: **146 чанков**, читаемый русский текст (`cyr_ratio ≈ 0.98`).
- OCR 35 страниц на CPU занимает несколько минут — выполняется в Celery при pipeline.

## Зависимости (backend)

Добавлены: `pgvector`, `openai`, `httpx`, `pymupdf`, `python-docx`, `easyocr`.

## Документы в репозитории

- `RAGPLAN.md` — план и `[улучшить]` на будущее
- `RAG_DONE.md` — этот файл (факт сделанного)

## Как поднять

1. Скопировать `.env.example` → `.env`, заполнить секреты и `LLM_API_KEY`.
2. `docker compose up --build`
3. Загрузить эталон: `POST /api/rag/reference`
4. Загрузить документ ИС: `POST /api/rag/analyze`
5. Смотреть результат: `GET /api/rag/analyze/{id}`

Запросы к cookie/upload-эндпоинтам — с заголовком `X-Requested-With: XMLHttpRequest` и Bearer JWT, как в auth.
