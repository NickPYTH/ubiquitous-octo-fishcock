import logging

from apps.rag.models import Analysis, AnalysisMessage, Chunk
from apps.rag.services.llm import chat
from apps.rag.services.pgsearch import ScoredChunk, hybrid_search

logger = logging.getLogger(__name__)

MAX_MESSAGE = 4000
HISTORY_LIMIT = 16
PASSAGE_LIMIT = 4
PASSAGE_CHARS = 1500

STATUS_LABEL = {
    "FULFILLED": "покрыто",
    "PARTIAL": "частично",
    "GAP": "не подтверждено",
    "N/A": "не применяется",
    "pending": "в очереди",
    "running": "идёт анализ",
    "done": "готово",
    "failed": "ошибка",
}


def list_messages(analysis: Analysis) -> list[AnalysisMessage]:
    return list(analysis.messages.all())


def _clip(value: object, limit: int) -> str:
    return str(value or "").replace("\x00", "").strip()[:limit]


def _findings_block(report: dict) -> str:
    findings = report.get("findings") if isinstance(report.get("findings"), list) else []
    lines: list[str] = []
    for item in findings:
        if not isinstance(item, dict):
            continue
        status = STATUS_LABEL.get(str(item.get("status")), str(item.get("status") or ""))
        lines.append(
            " | ".join(
                [
                    _clip(item.get("req_id"), 40) or "без кода",
                    status,
                    _clip(item.get("requirement"), 220),
                    _clip(item.get("rationale"), 300),
                ]
            )
        )
    return "\n".join(lines) or "Пунктов пока нет."


def _passages(document_id: int, question: str) -> str:
    hits: list[ScoredChunk] = []
    try:
        hits = hybrid_search(question, document_id, PASSAGE_LIMIT)
    except Exception:
        logger.warning("chat retrieval failed document_id=%s", document_id, exc_info=True)
    if not hits:
        chunks = Chunk.objects.filter(document_id=document_id).order_by("ordinal")[:3]
        hits = [ScoredChunk(chunk=chunk, score=0.0) for chunk in chunks]
    parts = []
    for hit in hits:
        text = _clip(hit.chunk.text, PASSAGE_CHARS)
        if text:
            section = f", {hit.chunk.section_path}" if hit.chunk.section_path else ""
            parts.append(f"[фрагмент {hit.chunk.ordinal + 1}{section}]\n{text}")
    return "\n\n".join(parts) or "Фрагментов документа нет."


def _system_prompt(analysis: Analysis, question: str) -> str:
    report = analysis.report if isinstance(analysis.report, dict) else {}
    summary = report.get("summary") if isinstance(report.get("summary"), dict) else {}
    summary_line = ", ".join(f"{key}: {value}" for key, value in summary.items()) or "нет"
    early = "да" if report.get("early_exit") else "нет"
    return (
        "Ты помощник аудитора по приказу ФСТЭК № 117. Отвечай по-русски, коротко и по существу.\n"
        "Опирайся на результат анализа и приведённые фрагменты документа. "
        "Если в них нет ответа, прямо скажи, что по этому анализу это не подтверждено.\n"
        "Не выдумывай цитаты, номера пунктов и факты, которых нет в контексте.\n\n"
        f"Документ: {analysis.target.original_name}\n"
        f"Статус анализа: {STATUS_LABEL.get(analysis.status, analysis.status)}\n"
        f"Сводка: {summary_line}\n"
        f"Ранний выход: {early}. {_clip(report.get('early_reason'), 400)}\n"
        f"Ошибка анализа: {_clip(analysis.error, 400) or 'нет'}\n\n"
        f"Пункты анализа:\n{_findings_block(report)}\n\n"
        f"Фрагменты документа по текущему вопросу:\n{_passages(analysis.target_id, question)}"
    )


def ask(analysis: Analysis, message: str) -> list[AnalysisMessage]:
    text = message.strip()
    if not text:
        raise ValueError("Введите сообщение")
    if len(text) > MAX_MESSAGE:
        raise ValueError("Сообщение слишком длинное")
    user = AnalysisMessage.objects.create(
        analysis=analysis,
        role=AnalysisMessage.Role.USER,
        content=text,
    )
    history = list(analysis.messages.order_by("created_at", "id"))
    payload = [{"role": "system", "content": _system_prompt(analysis, text)}]
    for item in history[-HISTORY_LIMIT:]:
        role = "assistant" if item.role == AnalysisMessage.Role.ASSISTANT else "user"
        payload.append({"role": role, "content": item.content})
    try:
        reply = chat(payload, temperature=0.2)
    except RuntimeError:
        logger.exception("analysis chat failed analysis_id=%s", analysis.pk)
        user.delete()
        raise RuntimeError("Не удалось получить ответ") from None
    AnalysisMessage.objects.create(
        analysis=analysis,
        role=AnalysisMessage.Role.ASSISTANT,
        content=reply,
    )
    return list_messages(analysis)
