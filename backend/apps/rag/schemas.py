from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Literal, Self

from django.conf import settings
from ninja import Schema
from ninja.files import UploadedFile
from pydantic import BaseModel, Field, field_validator, model_validator


class DocumentKind(str, Enum):
    REFERENCE = "reference"
    TARGET = "target"


class ErrorOut(Schema):
    detail: str


class ChunkOut(Schema):
    ordinal: int
    section_path: str
    text: str


class DocumentOut(Schema):
    id: int
    kind: str
    title: str
    original_name: str
    status: str
    error: str
    chunk_count: int
    pages_done: int
    pages_total: int
    content_hash: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AnalysisOut(Schema):
    id: int
    status: str
    error: str
    target_id: int
    target_name: str = ""
    reference_id: int | None
    report: dict
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ChatMessageOut(Schema):
    id: int
    role: str
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatIn(Schema):
    message: str


class AnalysisListOut(Schema):
    id: int
    status: str
    error: str
    target_id: int
    target_name: str
    reference_id: int | None
    summary: dict
    early_exit: bool
    early_reason: str
    created_at: datetime
    updated_at: datetime


class ReferenceUploadOut(Schema):
    detail: str
    document: DocumentOut
    profile: str | None = None


class AnalyzeUploadOut(Schema):
    detail: str
    document: DocumentOut
    analysis: AnalysisOut


class UploadKind(str, Enum):
    DOCUMENT = "document"
    PROFILE = "profile"


class UploadedPayload(BaseModel):
    filename: str
    data: bytes
    kind: UploadKind

    @field_validator("filename")
    @classmethod
    def normalize_filename(cls, value: str) -> str:
        name = Path(value or "").name.strip()
        if not name:
            raise ValueError("Нужно указать имя файла")
        return name

    @model_validator(mode="after")
    def validate_payload(self) -> Self:
        suffix = Path(self.filename).suffix.lower()
        allowed = {".json"} if self.kind == UploadKind.PROFILE else {".pdf", ".docx"}
        if suffix not in allowed:
            raise ValueError(f"Допустимые форматы: {', '.join(sorted(allowed))}")
        if not self.data:
            raise ValueError("Файл пустой")
        if len(self.data) > settings.RAG_MAX_UPLOAD_BYTES:
            raise ValueError("Файл слишком большой")
        return self

    @classmethod
    def from_upload(cls, uploaded: UploadedFile, kind: UploadKind) -> Self:
        return cls(filename=uploaded.name or "", data=uploaded.read(settings.RAG_MAX_UPLOAD_BYTES + 1), kind=kind)


class ChunkDraft(BaseModel):
    text: str
    section_path: str = ""


class DocumentStructure(BaseModel):
    tables: list[Any] = Field(default_factory=list)
    json_content: dict[str, Any] = Field(default_factory=dict)
    md_content: str = ""
    source: str = "docling"


class ConvertResult(BaseModel):
    chunks: list[ChunkDraft]
    structure: DocumentStructure


class DoclingConvertOptions(BaseModel):
    to_formats: list[Literal["chunks", "json", "md"]] = Field(
        default_factory=lambda: ["json", "md"]
    )
    do_ocr: bool = False
    # В образе docling-serve нет EasyOCR-весов → rapidocr (как auto в контейнере)
    ocr_engine: str = "rapidocr"
    ocr_lang: list[str] = Field(default_factory=list)
    force_ocr: bool = False

    def as_multipart_fields(self) -> list[tuple[str, tuple[None, str]]]:
        """Поля формы для httpx `files=` (data=list ломает multipart с файлом)."""
        rows: list[tuple[str, tuple[None, str]]] = []
        for fmt in self.to_formats:
            rows.append(("to_formats", (None, fmt)))
        rows.append(("do_ocr", (None, "true" if self.do_ocr else "false")))
        if self.ocr_engine:
            rows.append(("ocr_engine", (None, self.ocr_engine)))
        for lang in self.ocr_lang:
            rows.append(("ocr_lang", (None, lang)))
        rows.append(("force_ocr", (None, "true" if self.force_ocr else "false")))
        return rows


class DoclingChunkRaw(BaseModel):
    text: str = ""
    section_path: str = ""

    model_config = {"extra": "allow"}

    @model_validator(mode="before")
    @classmethod
    def normalize(cls, value: Any) -> dict[str, Any]:
        if isinstance(value, str):
            return {"text": value.strip(), "section_path": ""}
        if not isinstance(value, dict):
            return {"text": "", "section_path": ""}
        text = value.get("text") or value.get("content") or ""
        if isinstance(text, dict):
            text = text.get("text") or text.get("content") or ""
        meta = value.get("meta") if isinstance(value.get("meta"), dict) else {}
        headings = value.get("headings") or meta.get("headings")
        if isinstance(headings, list):
            section = " / ".join(str(h) for h in headings if h)
        else:
            section = str(headings or value.get("section_path") or "")
        return {"text": str(text).strip(), "section_path": section[:500]}

    def to_draft(self) -> ChunkDraft | None:
        if not self.text:
            return None
        return ChunkDraft(text=self.text, section_path=self.section_path)


class DoclingDocumentPayload(BaseModel):
    chunks: list[Any] = Field(default_factory=list)
    json_content: dict[str, Any] | None = None
    md_content: str | None = None
    text_content: str | None = None

    model_config = {"extra": "allow"}

    def drafts(self) -> list[ChunkDraft]:
        from_chunks = [
            d for item in self.chunks if (d := DoclingChunkRaw.model_validate(item).to_draft())
        ]
        if from_chunks:
            return from_chunks
        md = str(self.md_content or self.text_content or "").strip()
        if md:
            return [ChunkDraft(text=md, section_path="")]
        return []

    def structure_for(self, source: str) -> DocumentStructure:
        return DocumentStructure(
            tables=list((self.json_content or {}).get("tables") or []),
            json_content=self.json_content or {},
            md_content=str(self.md_content or self.text_content or ""),
            source=source,
        )


class DoclingServeResponse(BaseModel):
    document: DoclingDocumentPayload

    model_config = {"extra": "allow"}


class FactModel(BaseModel):
    fact_id: str
    entity: str = "ИС"
    attribute: str
    value: str
    source: str
    confidence: float = 0.8
    extractor: str = ""


class FindingStatus(str, Enum):
    FULFILLED = "FULFILLED"
    PARTIAL = "PARTIAL"
    GAP = "GAP"
    NA = "N/A"


GAP_LIKE = frozenset({FindingStatus.GAP, FindingStatus.PARTIAL})
NEEDS_QUOTE = frozenset({FindingStatus.FULFILLED, FindingStatus.PARTIAL})
DEFAULT_STATUSES = [status.value for status in FindingStatus]


class FindingModel(BaseModel):
    req_id: str | None = None
    requirement: str = ""
    status: FindingStatus
    confidence: float
    rationale: str
    source_fact: dict[str, Any] | None = None
    remediation: str = ""
    method: str
    evidence: list[dict[str, Any]] | None = None


class AnalysisReport(BaseModel):
    mode: str = "fact_graph"
    profile: str | None = None
    target_id: int
    facts: list[FactModel] = Field(default_factory=list)
    findings: list[FindingModel] = Field(default_factory=list)
    gaps: list[FindingModel] = Field(default_factory=list)
    summary: dict[str, int] = Field(default_factory=dict)
    early_exit: bool = False
    early_reason: str = ""


class FactSchemaItem(BaseModel):
    attribute: str
    description: str = ""
    ib_signal: bool = False
    spacy_patterns: list[Any] = Field(default_factory=list)
    value_from_regex: str | None = None
    value_template: str | None = None

    model_config = {"extra": "allow"}


class Requirement(BaseModel):
    req_id: str
    text: str = ""
    attribute: str | None = None
    on_missing: str = "grey"
    applies_if: Any = Field(default_factory=lambda: ["always"])
    search_queries: list[str] = Field(default_factory=list)
    remediation: str = ""

    model_config = {"extra": "allow"}


class CompoundRule(BaseModel):
    id: str | None = None
    req_id: str | None = None
    when: Any = None
    require: str | None = None
    on_missing: str = "GAP"
    rationale: str = ""

    model_config = {"extra": "allow"}


class ProfilePrompts(BaseModel):
    extract_facts: str = (
        "Извлеки факты строго по списку attribute. "
        'Верни только JSON-массив {"fact_id","entity","attribute","value","source","confidence"}. '
        "source обязателен. Ничего не выдумывай. Если фактов нет — []."
    )
    classify: str = (
        "Классификатор соответствия. Не отвечай на требование как на вопрос. "
        "status: FULFILLED|PARTIAL|GAP|N/A. Нет подтверждения → GAP. "
        'JSON: {"status","confidence","rationale","quote","source_fact"}.'
    )

    model_config = {"extra": "allow"}


class GapProfile(BaseModel):
    profile: str | None = None
    requirements: list[Requirement]
    fact_schema: list[FactSchemaItem] = Field(default_factory=list)
    rules: list[CompoundRule] = Field(default_factory=list)
    statuses: list[str] = Field(default_factory=lambda: list(DEFAULT_STATUSES))
    prompts: ProfilePrompts = Field(default_factory=ProfilePrompts)

    model_config = {"extra": "allow"}

    @classmethod
    def from_mapping(cls, data: dict[str, Any]) -> Self:
        return cls.model_validate(data)

    @classmethod
    def from_bytes(cls, data: bytes) -> Self:
        import json

        try:
            payload = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Некорректный JSON профиля") from exc
        if not isinstance(payload, dict):
            raise ValueError("JSON профиля должен быть объектом")
        return cls.model_validate(payload)


class LlmFactItem(BaseModel):
    attribute: str
    value: str
    source: str
    entity: str = "ИС"
    confidence: float = 0.6
    fact_id: str | None = None

    model_config = {"extra": "allow"}


class GreyClassifyOut(BaseModel):
    status: FindingStatus = FindingStatus.GAP
    confidence: float | str = 0.6
    rationale: str = ""
    quote: str = ""
    source_fact: Any = None

    model_config = {"extra": "allow"}

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value: Any) -> str:
        return str(value or FindingStatus.GAP.value).upper()

    @field_validator("quote", "rationale", mode="before")
    @classmethod
    def coerce_text(cls, value: Any) -> str:
        return "" if value is None else str(value)

    def confidence_float(self) -> float:
        if isinstance(self.confidence, (int, float)):
            return float(self.confidence)
        return {"high": 0.85, "medium": 0.6, "low": 0.35}.get(str(self.confidence).strip().lower(), 0.6)

    def to_finding(
        self,
        req: Requirement,
        method: str,
        statuses: list[str],
        evidence: list[dict[str, Any]] | None = None,
    ) -> FindingModel:
        status = self.status if self.status.value in statuses else FindingStatus.GAP
        rationale = self.rationale
        quote = self.quote.strip()
        if status in NEEDS_QUOTE and not quote:
            status = FindingStatus.GAP
            rationale = f"{rationale} ; без цитаты".strip(" ;")
        source_fact = {"source": quote, "value": self.source_fact} if quote else None
        remediation = req.remediation if status in GAP_LIKE else ""
        return FindingModel(
            req_id=req.req_id,
            requirement=req.text,
            status=status,
            confidence=self.confidence_float(),
            rationale=rationale,
            source_fact=source_fact,
            remediation=remediation,
            method=method,
            evidence=evidence,
        )


class TeiRerankItem(BaseModel):
    index: int
    score: float = 0.0

    model_config = {"extra": "allow"}


class TeiRerankResponse(BaseModel):
    """Нормализует разные формы ответа TEI /rerank к списку score по порядку texts."""

    scores: list[float]

    @model_validator(mode="before")
    @classmethod
    def normalize(cls, value: Any) -> dict[str, Any]:
        if isinstance(value, dict) and "scores" in value:
            return {"scores": [float(x) for x in value["scores"]]}
        if isinstance(value, list) and value and isinstance(value[0], (int, float)):
            return {"scores": [float(x) for x in value]}
        if isinstance(value, list):
            items = [TeiRerankItem.model_validate(item) for item in value if isinstance(item, dict)]
            size = max((item.index for item in items), default=-1) + 1
            scores = [0.0] * size
            for item in items:
                scores[item.index] = item.score
            return {"scores": scores}
        return {"scores": []}

    def aligned(self, size: int) -> list[float]:
        if len(self.scores) == size:
            return self.scores
        if not self.scores:
            return []
        padded = list(self.scores[:size])
        if len(padded) < size:
            padded.extend([0.0] * (size - len(padded)))
        return padded
