from concurrent.futures import ThreadPoolExecutor, as_completed

import httpx
from django.conf import settings

_CLIENT: httpx.Client | None = None
EMBED_HTTP_TIMEOUT_SEC = 120.0


def get_client() -> httpx.Client:
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = httpx.Client(timeout=EMBED_HTTP_TIMEOUT_SEC)
    return _CLIENT


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    try:
        response = get_client().post(
            f"{settings.EMBEDDINGS_URL}/embed",
            json={"inputs": texts},
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Сервис эмбеддингов недоступен: {exc}") from exc
    data = response.json()
    if not isinstance(data, list) or len(data) != len(texts):
        raise RuntimeError("Некорректный ответ сервиса эмбеддингов")
    return [[float(x) for x in item] for item in data]


def embed_texts_parallel(texts: list[str]) -> list[list[float]]:
    """Параллельные батчи к TEI — основной выигрыш на сотнях чанков."""
    if not texts:
        return []
    batch_size = max(int(settings.RAG_EMBED_BATCH_SIZE), 1)
    workers = max(int(settings.RAG_EMBED_CONCURRENCY), 1)
    if len(texts) <= batch_size:
        return embed_texts(texts)

    batches = [texts[i : i + batch_size] for i in range(0, len(texts), batch_size)]
    by_index: dict[int, list[list[float]]] = {}
    with ThreadPoolExecutor(max_workers=min(workers, len(batches))) as pool:
        futures = {pool.submit(embed_texts, batch): index for index, batch in enumerate(batches)}
        for future in as_completed(futures):
            by_index[futures[future]] = future.result()

    vectors: list[list[float]] = []
    for index in range(len(batches)):
        vectors.extend(by_index[index])
    if len(vectors) != len(texts):
        raise RuntimeError("Некорректный размер ответа эмбеддингов")
    return vectors


def embed_text(text: str) -> list[float]:
    return embed_texts([text])[0]
