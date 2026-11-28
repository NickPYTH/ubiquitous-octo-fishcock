import json
import re
from pathlib import Path
from typing import Any

from django.conf import settings

from apps.rag.models import Analysis, Document
from apps.rag.schemas import (
    AnalysisReport,
    CompoundRule,
    FactModel,
    FactSchemaItem,
    FindingModel,
    FindingStatus,
    GAP_LIKE,
    GapProfile,
    GreyClassifyOut,
    LlmFactItem,
    Requirement,
)
from apps.rag.services.chunking import cyr_ratio
from apps.rag.services.llm import chat
from apps.rag.services.pgsearch import ScoredChunk, search_for_requirement
from apps.rag.services.pipeline import run_pipeline

SEED_DIR = Path(__file__).resolve().parent.parent / "data" / "requirements"
_SPACY_CACHE: dict[str, object] = {}
CORPUS_MD_CHARS = 8000
CORPUS_TABLE_LIMIT = 20
CORPUS_TABLE_CHARS = 500
CORPUS_CHUNK_LIMIT = 40
SPACY_WINDOW_CHARS = 8000
LLM_CORPUS_CHARS = 12000



def seed_profile_path() -> Path:
    name = (settings.RAG_PROFILE or "fstec-117").strip()
    path = SEED_DIR / f"{name}.json"
    if not path.exists():
        raise RuntimeError(f"Нет seed-профиля {path.name}")
    return path


def load_profile() -> GapProfile:
    uploaded = (
        Document.objects.filter(
            kind=Document.Kind.REFERENCE,
            status=Document.Status.READY,
            original_name__iendswith=".json",
        )
        .order_by("-updated_at")
        .first()
    )
    if uploaded and isinstance(uploaded.structure, dict) and uploaded.structure.get("requirements"):
        return GapProfile.from_mapping(uploaded.structure)
    return GapProfile.from_mapping(json.loads(seed_profile_path().read_text(encoding="utf-8")))


def parse_json_payload(raw: str) -> Any:
    text = raw.strip()
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fenced:
        text = fenced.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def make_finding(
    req: Requirement,
    status: FindingStatus,
    confidence: float,
    rationale: str,
    method: str,
    statuses: list[str],
    source_fact: dict[str, Any] | None = None,
    evidence: list[dict[str, Any]] | None = None,
    remediation: str | None = None,
) -> FindingModel:
    if status.value not in statuses:
        status = FindingStatus.GAP
    if remediation is None:
        remediation = req.remediation if status in GAP_LIKE else ""
    return FindingModel(
        req_id=req.req_id,
        requirement=req.text,
        status=status,
        confidence=float(confidence),
        rationale=rationale,
        source_fact=source_fact,
        remediation=remediation,
        method=method,
        evidence=evidence,
    )


def append_fact(
    facts: list[FactModel],
    attribute: str,
    value: str,
    source: str,
    extractor: str,
    entity: str = "ИС",
    confidence: float = 0.9,
) -> None:
    if not attribute or not value or not source:
        return
    facts.append(
        FactModel(
            fact_id=f"{extractor}-{attribute}-{len(facts) + 1}",
            entity=entity,
            attribute=attribute,
            value=str(value).strip(),
            source=str(source).strip()[:500],
            confidence=float(confidence),
            extractor=extractor,
        )
    )


def document_corpus(document: Document, limit: int = CORPUS_CHUNK_LIMIT) -> str:
    parts: list[str] = []
    structure = document.structure or {}
    md = str(structure.get("md_content") or "")
    use_md = bool(md) and cyr_ratio(md) >= 0.35
    if use_md:
        parts.append(md[:CORPUS_MD_CHARS])
    for table in (structure.get("tables") or [])[:CORPUS_TABLE_LIMIT]:
        parts.append("[table] " + json.dumps(table, ensure_ascii=False)[:CORPUS_TABLE_CHARS])
    if not use_md:
        for chunk in document.chunks.all().order_by("ordinal")[:limit]:
            prefix = f"[{chunk.section_path}] " if chunk.section_path else ""
            parts.append(prefix + chunk.text)
    return "\n\n".join(parts)


def build_ruler(fact_schema: list[FactSchemaItem]):
    import spacy

    key = json.dumps(
        [(item.attribute, item.spacy_patterns) for item in fact_schema],
        ensure_ascii=False,
        sort_keys=True,
    )
    cached = _SPACY_CACHE.get(key)
    if cached is not None:
        return cached

    nlp = spacy.blank("ru")
    ruler = nlp.add_pipe("entity_ruler")
    patterns = [
        {"label": item.attribute, "pattern": pattern}
        for item in fact_schema
        for pattern in item.spacy_patterns
    ]
    if patterns:
        ruler.add_patterns(patterns)
    _SPACY_CACHE[key] = nlp
    return nlp


def resolve_value(item: FactSchemaItem, text: str, fallback: str) -> str:
    if not item.value_from_regex:
        return fallback
    match = re.search(item.value_from_regex, text, re.I)
    if not match:
        return fallback
    template = item.value_template or "{1}"
    captured = match.group(1) if match.lastindex else match.group(0)
    return template.replace("{1}", captured).replace("{last}", captured)


def extract_facts_spacy(corpus: str, fact_schema: list[FactSchemaItem]) -> list[FactModel]:
    if not corpus.strip() or not fact_schema:
        return []
    nlp = build_ruler(fact_schema=fact_schema)
    by_attr = {item.attribute: item for item in fact_schema}
    facts: list[FactModel] = []
    for start in range(0, len(corpus), SPACY_WINDOW_CHARS):
        piece = corpus[start : start + SPACY_WINDOW_CHARS]
        for ent in nlp(piece).ents:
            item = by_attr.get(ent.label_)
            if not item:
                continue
            ctx = piece[max(0, ent.start_char - 40) : ent.end_char + 40]
            value = resolve_value(item=item, text=ctx, fallback=ent.text.strip() or "mentioned")
            append_fact(
                facts,
                attribute=ent.label_,
                value=value,
                source=ctx.strip() or ent.text,
                extractor="spacy",
                confidence=0.88,
            )
    return facts


def extract_facts_llm(
    corpus: str,
    fact_schema: list[FactSchemaItem],
    prompt: str,
) -> list[FactModel]:
    if not corpus.strip() or not settings.LLM_API_KEY or not fact_schema:
        return []
    attrs = [{"attribute": i.attribute, "description": i.description} for i in fact_schema]
    raw = chat(
        [
            {"role": "system", "content": prompt},
            {
                "role": "user",
                "content": (
                    f"Атрибуты:\n{json.dumps(attrs, ensure_ascii=False)}\n\n"
                    f"Текст:\n{corpus[:LLM_CORPUS_CHARS]}"
                ),
            },
        ]
    )
    data = parse_json_payload(raw)
    if not isinstance(data, list):
        return []
    allowed = {i.attribute for i in fact_schema}
    facts: list[FactModel] = []
    for row in data:
        try:
            item = LlmFactItem.model_validate(row)
        except Exception:
            continue
        if item.attribute not in allowed or not item.value or not item.source:
            continue
        append_fact(
            facts,
            attribute=item.attribute,
            value=item.value,
            source=item.source,
            extractor="llm",
            entity=item.entity,
            confidence=item.confidence,
        )
    return facts


def merge_facts(*groups: list[FactModel]) -> list[FactModel]:
    merged: list[FactModel] = []
    seen: set[tuple[str, str]] = set()
    for group in groups:
        for fact in group:
            key = (fact.attribute, fact.value.lower())
            if key in seen:
                continue
            seen.add(key)
            merged.append(fact)
    return merged


def extract_facts(document: Document, profile: GapProfile) -> list[FactModel]:
    corpus = document_corpus(document=document)
    spacy_facts = extract_facts_spacy(corpus=corpus, fact_schema=profile.fact_schema)
    if not has_ib_signal(facts=spacy_facts, profile=profile):
        return spacy_facts
    return merge_facts(
        spacy_facts,
        extract_facts_llm(
            corpus=corpus,
            fact_schema=profile.fact_schema,
            prompt=profile.prompts.extract_facts,
        ),
    )


def fact_map(facts: list[FactModel]) -> dict[str, list[FactModel]]:
    mapping: dict[str, list[FactModel]] = {}
    for fact in facts:
        mapping.setdefault(fact.attribute, []).append(fact)
    return mapping


def has_ib_signal(facts: list[FactModel], profile: GapProfile) -> bool:
    signal = {item.attribute for item in profile.fact_schema if item.ib_signal}
    return bool({f.attribute for f in facts} & signal)


def matches_condition(condition, fmap: dict[str, list[FactModel]]) -> bool:
    if condition in (None, "always", ["always"]):
        return True
    if isinstance(condition, str):
        return condition == "always" or condition in fmap
    if isinstance(condition, list):
        return all(matches_condition(item, fmap) for item in condition)
    if isinstance(condition, dict):
        if "all" in condition:
            return all(attr in fmap for attr in condition["all"])
        if "any" in condition:
            return any(attr in fmap for attr in condition["any"])
    return False


def is_applicable(req: Requirement, facts: list[FactModel]) -> bool:
    return matches_condition(req.applies_if, fact_map(facts))


def apply_rules(profile: GapProfile, facts: list[FactModel]) -> tuple[list[FindingModel], list[Requirement]]:
    fmap = fact_map(facts)
    statuses = profile.statuses
    decided: list[FindingModel] = []
    grey: list[Requirement] = []
    decided_ids: set[str] = set()

    for req in profile.requirements:
        if not is_applicable(req=req, facts=facts):
            decided.append(
                make_finding(
                    req,
                    status=FindingStatus.NA,
                    confidence=1.0,
                    rationale="Не применимо по applies_if",
                    method="applicability",
                    statuses=statuses,
                    remediation="",
                )
            )
            decided_ids.add(req.req_id)
            continue

        attr = req.attribute
        on_missing = (req.on_missing or "grey").upper()
        if attr and attr in fmap:
            fact = fmap[attr][0]
            decided.append(
                make_finding(
                    req,
                    status=FindingStatus.FULFILLED,
                    confidence=fact.confidence,
                    rationale=f"Факт {attr}={fact.value}",
                    method="rule",
                    statuses=statuses,
                    source_fact=fact.model_dump(),
                    remediation="",
                )
            )
            decided_ids.add(req.req_id)
            continue

        if attr and on_missing == FindingStatus.GAP.value:
            decided.append(
                make_finding(
                    req,
                    status=FindingStatus.GAP,
                    confidence=0.9,
                    rationale=f"Нет факта «{attr}»",
                    method="rule",
                    statuses=statuses,
                )
            )
            decided_ids.add(req.req_id)
            continue

        grey.append(req)

    req_by_id = {r.req_id: r for r in profile.requirements}
    for rule in profile.rules:
        if not isinstance(rule, CompoundRule):
            rule = CompoundRule.model_validate(rule)
        req_id = rule.req_id
        if not req_id or req_id in decided_ids:
            continue
        req = req_by_id.get(req_id)
        if not req or not matches_condition(rule.when, fmap):
            continue
        if rule.require and rule.require in fmap:
            continue
        if (rule.on_missing or FindingStatus.GAP.value).upper() != FindingStatus.GAP.value:
            continue
        decided.append(
            make_finding(
                req,
                status=FindingStatus.GAP,
                confidence=0.92,
                rationale=rule.rationale or f"Правило {rule.id}: нет {rule.require}",
                method="compound_rule",
                statuses=statuses,
            )
        )
        decided_ids.add(req_id)

    grey = [req for req in grey if req.req_id not in decided_ids]
    return decided, grey


def classify_grey(req: Requirement, hits: list[ScoredChunk], profile: GapProfile) -> FindingModel:
    statuses = profile.statuses
    prompt = profile.prompts.classify

    if not hits:
        return make_finding(
            req,
            status=FindingStatus.GAP,
            confidence=0.85,
            rationale="Нет релевантных фрагментов",
            method="grey_empty",
            statuses=statuses,
            evidence=[],
        )

    context = "\n\n".join(
        f"[chunk={hit.chunk.ordinal}; score={hit.score:.4f}; section={hit.chunk.section_path}]\n{hit.chunk.text}"
        for hit in hits
    )
    evidence = [
        {"chunk_ordinal": hit.chunk.ordinal, "score": hit.score, "text": hit.chunk.text}
        for hit in hits
    ]

    if not settings.LLM_API_KEY:
        return make_finding(
            req,
            status=FindingStatus.PARTIAL,
            confidence=0.4,
            rationale="Есть фрагменты, LLM недоступен",
            method="grey_no_llm",
            statuses=statuses,
            evidence=evidence,
        )

    raw = chat(
        [
            {"role": "system", "content": prompt},
            {
                "role": "user",
                "content": f"Требование ({req.req_id}):\n{req.text}\n\nФрагменты:\n{context}",
            },
        ]
    )
    data = parse_json_payload(raw)
    if not isinstance(data, dict):
        return make_finding(
            req,
            status=FindingStatus.GAP,
            confidence=0.5,
            rationale=(raw or "")[:500],
            method="grey_classify",
            statuses=statuses,
            evidence=evidence,
        )

    return GreyClassifyOut.model_validate(data).to_finding(
        req,
        method="grey_classify",
        statuses=statuses,
        evidence=evidence,
    )


def early_exit_findings(profile: GapProfile, facts: list[FactModel]) -> list[FindingModel]:
    statuses = profile.statuses
    findings: list[FindingModel] = []
    for req in profile.requirements:
        if is_applicable(req=req, facts=facts):
            findings.append(
                make_finding(
                    req,
                    status=FindingStatus.GAP,
                    confidence=0.95,
                    rationale="Мало ИБ-фактов; полный прогон не выполнялся",
                    method="early_exit",
                    statuses=statuses,
                )
            )
        else:
            findings.append(
                make_finding(
                    req,
                    status=FindingStatus.NA,
                    confidence=1.0,
                    rationale="Не применимо / нет базы для оценки",
                    method="early_exit",
                    statuses=statuses,
                    remediation="",
                )
            )
    return findings


def build_report(
    target_id: int,
    profile: GapProfile,
    facts: list[FactModel],
    findings: list[FindingModel],
    early_exit: bool = False,
    early_reason: str = "",
) -> dict:
    summary = {key: 0 for key in profile.statuses}
    summary["total"] = len(findings)
    for item in findings:
        key = item.status.value
        if key in summary:
            summary[key] += 1
    gaps = [item for item in findings if item.status in GAP_LIKE]
    return AnalysisReport(
        mode="fact_graph",
        profile=profile.profile,
        target_id=target_id,
        facts=facts,
        findings=findings,
        gaps=gaps,
        summary=summary,
        early_exit=early_exit,
        early_reason=early_reason,
    ).model_dump(mode="json")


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
            raise RuntimeError(target.error or "Документ не проиндексирован")

        profile = load_profile()
        facts = extract_facts(target, profile)
        ib = has_ib_signal(facts, profile)

        if not facts or not ib:
            findings = early_exit_findings(profile, facts)
            analysis.report = build_report(
                target.pk,
                profile,
                facts,
                findings,
                early_exit=True,
                early_reason="Нет ib_signal по fact_schema",
            )
        else:
            decided, grey = apply_rules(profile, facts)
            findings = list(decided)
            for req in grey:
                findings.append(
                    classify_grey(req, search_for_requirement(req, target.pk), profile)
                )
            findings.sort(key=lambda item: item.req_id or "")
            analysis.report = build_report(target.pk, profile, facts, findings)

        analysis.status = Analysis.Status.DONE
        analysis.error = ""
        analysis.save(update_fields=["report", "status", "error", "updated_at"])
    except Exception as exc:
        analysis.status = Analysis.Status.FAILED
        analysis.error = str(exc) or "Ошибка анализа"
        analysis.save(update_fields=["status", "error", "updated_at"])
        raise
    return analysis
