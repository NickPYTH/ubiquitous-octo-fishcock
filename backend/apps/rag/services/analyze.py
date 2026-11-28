import json
import re

from apps.rag.models import Analysis, Document
from apps.rag.services.llm import chat
from apps.rag.services.pgsearch import active_reference, search_chunks
from apps.rag.services.pipeline import run_pipeline

SYSTEM_PROMPT = (
    "Ты аудитор информационной безопасности. "
    "Сравни требование эталона с фрагментами документации ИС. "
    "Отвечай строго по переданным фрагментам, ничего не выдумывай. "
    "Если во фрагментах нет данных — статус not_found. "
    "Верни только JSON-объект с полями: "
    'status (covered|partial|missing|not_found), comment (строка), quotes (массив строк-цитат).'
)


def fail(analysis: Analysis, exc: Exception) -> None:
    analysis.status = Analysis.Status.FAILED
    analysis.error = str(exc) or "Ошибка анализа"
    analysis.save(update_fields=["status", "error", "updated_at"])


def run_analysis(analysis_id: int) -> Analysis:
    analysis = Analysis.objects.select_related("target", "reference").get(pk=analysis_id)
    analysis.status = Analysis.Status.RUNNING
    analysis.error = ""
    analysis.save(update_fields=["status", "error", "updated_at"])
    try:
        target = analysis.target
        if target.status != Document.Status.READY:
            run_pipeline(target.pk)
            target.refresh_from_db()
        if target.status != Document.Status.READY:
            raise RuntimeError(target.error or "Документация ИС не проиндексирована")

        reference = analysis.reference or active_reference()
        if reference is None or reference.status != Document.Status.READY:
            raise RuntimeError("Эталон не загружен или не проиндексирован")
        analysis.reference = reference
        analysis.save(update_fields=["reference", "updated_at"])

        findings = []
        for req in reference.chunks.all().order_by("ordinal"):
            hits = search_chunks(req.text, target.pk)
            context = (
                "\n\n".join(f"[chunk={c.ordinal}; distance={d:.4f}]\n{c.text}" for c, d in hits)
                or "Фрагменты не найдены."
            )
            raw = chat(
                [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": f"Требование эталона:\n{req.text}\n\nФрагменты документации ИС:\n{context}",
                    },
                ]
            )
            findings.append(
                {
                    "requirement_ordinal": req.ordinal,
                    "requirement": req.text,
                    "evidence": [{"chunk_ordinal": c.ordinal, "distance": d, "text": c.text} for c, d in hits],
                    "result": parse_llm_json(raw),
                }
            )
        analysis.report = {
            "reference_id": reference.pk,
            "target_id": target.pk,
            "findings": findings,
            "summary": summarize(findings),
        }
        analysis.status = Analysis.Status.DONE
        analysis.error = ""
        analysis.save(update_fields=["report", "status", "error", "updated_at"])
    except Exception as exc:
        fail(analysis, exc)
        raise
    return analysis


def parse_llm_json(raw: str) -> dict:
    text = raw.strip()
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fenced:
        text = fenced.group(1).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return {"status": "not_found", "comment": raw, "quotes": []}
    status = data.get("status", "not_found") if isinstance(data, dict) else "not_found"
    if status not in {"covered", "partial", "missing", "not_found"}:
        status = "not_found"
    quotes = data.get("quotes") if isinstance(data, dict) else None
    return {
        "status": status,
        "comment": str(data.get("comment", "")) if isinstance(data, dict) else raw,
        "quotes": [str(q) for q in quotes] if isinstance(quotes, list) else [],
    }


def summarize(findings: list[dict]) -> dict[str, int]:
    counts = {"covered": 0, "partial": 0, "missing": 0, "not_found": 0, "total": len(findings)}
    for item in findings:
        status = item.get("result", {}).get("status", "not_found")
        if status in counts:
            counts[status] += 1
    return counts
