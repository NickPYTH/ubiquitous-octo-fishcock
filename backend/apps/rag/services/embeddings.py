import httpx
from django.conf import settings


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    try:
        response = httpx.post(f"{settings.EMBEDDINGS_URL}/embed", json={"inputs": texts}, timeout=120.0)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Сервис эмбеддингов недоступен: {exc}") from exc
    data = response.json()
    if not isinstance(data, list) or len(data) != len(texts):
        raise RuntimeError("Некорректный ответ сервиса эмбеддингов")
    return [[float(x) for x in item] for item in data]


def embed_text(text: str) -> list[float]:
    return embed_texts([text])[0]
