from django.conf import settings
from openai import OpenAI


def get_client() -> OpenAI:
    if not settings.LLM_API_KEY:
        raise RuntimeError("Задайте LLM_API_KEY в окружении")
    return OpenAI(api_key=settings.LLM_API_KEY, base_url=settings.LLM_BASE_URL)


def chat(messages: list[dict[str, str]], temperature: float = 0.1) -> str:
    try:
        response = get_client().chat.completions.create(
            model=settings.LLM_MODEL,
            messages=messages,
            temperature=temperature,
        )
    except Exception as exc:
        raise RuntimeError(f"Ошибка LLM: {exc}") from exc
    content = response.choices[0].message.content if response.choices else None
    if not content:
        raise RuntimeError("Пустой ответ LLM")
    return content.strip()
