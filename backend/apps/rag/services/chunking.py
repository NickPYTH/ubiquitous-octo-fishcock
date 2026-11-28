from collections.abc import Callable
import tempfile
from pathlib import Path

import httpx
from django.conf import settings

from apps.rag.schemas import (
    ChunkDraft,
    ConvertResult,
    DoclingChunkRaw,
    DoclingConvertOptions,
    DoclingDocumentPayload,
    DoclingServeResponse,
)

_DOC_CONVERTER: dict[str, object] | None = None
SECTION_PATH_MAX = 512


def _clip_section(section: str) -> str:
    section = (section or "").strip()
    if len(section) <= SECTION_PATH_MAX:
        return section
    return section[: SECTION_PATH_MAX - 1] + "…"




def needs_ocr(filename: str) -> bool:
    mode = (settings.RAG_DOCLING_OCR or "auto").strip().lower()
    if mode in {"1", "true", "yes", "on"}:
        return True
    if mode in {"0", "false", "no", "off"}:
        return False
    return Path(filename).suffix.lower() == ".pdf"


def cyr_ratio(text: str) -> float:
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for ch in letters if ("А" <= ch <= "я") or ch in "ёЁ") / len(letters)


def merge_chunks(chunks: list[ChunkDraft], max_chars: int) -> list[ChunkDraft]:
    if max_chars <= 0 or len(chunks) <= 1:
        return [_clip_draft(c) for c in chunks]
    merged: list[ChunkDraft] = []
    buf_text: list[str] = []
    section = ""
    size = 0
    for chunk in chunks:
        piece = chunk.text.strip()
        if not piece:
            continue
        extra = len(piece) + (1 if buf_text else 0)
        if buf_text and size + extra > max_chars:
            merged.append(ChunkDraft(text="\n".join(buf_text), section_path=_clip_section(section)))
            buf_text, section, size = [piece], chunk.section_path, len(piece)
            continue
        if not buf_text:
            section = chunk.section_path
        elif chunk.section_path and chunk.section_path != section:
            section = f"{section} / {chunk.section_path}" if section else chunk.section_path
        buf_text.append(piece)
        size += extra
    if buf_text:
        merged.append(ChunkDraft(text="\n".join(buf_text), section_path=_clip_section(section)))
    return [_clip_draft(c) for c in (merged or chunks)]


def _clip_draft(chunk: ChunkDraft) -> ChunkDraft:
    return ChunkDraft(text=chunk.text, section_path=_clip_section(chunk.section_path))


def _payload_to_result(payload: DoclingDocumentPayload, source: str) -> ConvertResult:
    drafts = payload.drafts()
    if not drafts:
        raise RuntimeError("Docling вернул пустой список chunks")
    return ConvertResult(
        chunks=merge_chunks(drafts, settings.RAG_CHUNK_MERGE_CHARS),
        structure=payload.structure_for(source),
    )


def convert_via_serve(filename: str, data: bytes) -> ConvertResult:
    base = (settings.DOCLING_URL or "").strip().rstrip("/")
    if not base:
        raise RuntimeError("DOCLING_URL пуст")
    ocr = needs_ocr(filename)
    # force_ocr на serve часто валит контейнер (OOM/disconnect) на больших PDF;
    # полный OCR остаётся в convert_via_lib fallback
    options = DoclingConvertOptions(do_ocr=ocr, force_ocr=False)
    suffix = Path(filename).suffix.lower()
    content_type = {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".doc": "application/msword",
    }.get(suffix, "application/octet-stream")
    # httpx: нельзя data=list + files — TypeError; все поля через files=
    form = [("files", (filename, data, content_type)), *options.as_multipart_fields()]
    with httpx.Client(timeout=float(settings.DOCLING_TIMEOUT)) as client:
        response = client.post(f"{base}/v1/convert/file", files=form)
        response.raise_for_status()
        body = DoclingServeResponse.model_validate(response.json())
    payload = body.document
    serve_chunks = [
        d for item in (payload.chunks or []) if (d := DoclingChunkRaw.model_validate(item).to_draft())
    ]
    if serve_chunks:
        return ConvertResult(
            chunks=merge_chunks(serve_chunks, settings.RAG_CHUNK_MERGE_CHARS),
            structure=payload.structure_for("docling-serve"),
        )
    # Serve часто не отдаёт chunks — режем json через HybridChunker локально
    if isinstance(payload.json_content, dict) and payload.json_content:
        from docling_core.types.doc import DoclingDocument

        return _docling_to_result(
            DoclingDocument.model_validate(payload.json_content),
            "docling-serve",
        )
    return _payload_to_result(payload, "docling-serve")


def get_doc_converter(*, ocr: bool, replace_broken: bool = False, force_full_page: bool = False):
    global _DOC_CONVERTER
    cache = _DOC_CONVERTER if isinstance(_DOC_CONVERTER, dict) else {}
    key = f"ocr={ocr}|broken={replace_broken}|full={force_full_page}"
    if key in cache:
        return cache[key]

    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    options = PdfPipelineOptions()
    options.do_ocr = ocr
    if ocr:
        ocr_opts = options.ocr_options
        if hasattr(ocr_opts, "replace_broken_text_layer"):
            ocr_opts.replace_broken_text_layer = bool(replace_broken or force_full_page)
        if hasattr(ocr_opts, "force_full_page_ocr"):
            ocr_opts.force_full_page_ocr = force_full_page
        # lang не трогаем: Auto OCR сам выбирает engine (ocrmac iso:ru / easyocr / rapidocr)

    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
    )
    cache[key] = converter
    _DOC_CONVERTER = cache
    return converter


def _docling_to_result(dl_doc, source: str) -> ConvertResult:
    from docling.chunking import HybridChunker

    chunker = HybridChunker(merge_peers=True)
    drafts: list[ChunkDraft] = []
    for chunk in chunker.chunk(dl_doc):
        text = ""
        if hasattr(chunker, "serialize"):
            text = str(chunker.serialize(chunk) or "").strip()
        if not text:
            text = str(getattr(chunk, "text", "") or "").strip()
        headings = getattr(chunk, "meta", None)
        section = ""
        if headings is not None and getattr(headings, "headings", None):
            section = " / ".join(str(h) for h in headings.headings if h)
        if text:
            drafts.append(ChunkDraft(text=text, section_path=_clip_section(section)))
    if not drafts:
        md = dl_doc.export_to_markdown() if hasattr(dl_doc, "export_to_markdown") else ""
        if not md.strip():
            raise RuntimeError("Docling lib: пустые chunks")
        drafts = [ChunkDraft(text=md.strip(), section_path="")]
    try:
        json_content = dl_doc.export_to_dict() if hasattr(dl_doc, "export_to_dict") else {}
    except Exception:
        json_content = {}
    md_content = dl_doc.export_to_markdown() if hasattr(dl_doc, "export_to_markdown") else ""
    payload = DoclingDocumentPayload(
        chunks=[d.model_dump() for d in drafts],
        json_content=json_content if isinstance(json_content, dict) else {},
        md_content=str(md_content or ""),
    )
    return _payload_to_result(payload, source)


def convert_via_lib(filename: str, data: bytes) -> ConvertResult:
    suffix = Path(filename).suffix or ".bin"
    is_pdf = suffix.lower() == ".pdf"
    ocr = needs_ocr(filename)
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(data)
        tmp_path = Path(tmp.name)
    try:
        # PDF с битым ToUnicode: сразу replace_broken + full-page OCR
        result = get_doc_converter(
            ocr=ocr,
            replace_broken=is_pdf and ocr,
            force_full_page=is_pdf and ocr,
        ).convert(str(tmp_path))
        return _docling_to_result(result.document, "docling-lib")
    finally:
        tmp_path.unlink(missing_ok=True)


def convert_document(
    filename: str,
    data: bytes,
    on_progress: Callable[[int, int], None] | None = None,
) -> ConvertResult:
    if on_progress:
        on_progress(0, 1)
    is_pdf = Path(filename).suffix.lower() == ".pdf"
    # PDF+OCR: сразу lib (ocrmac). Serve без force_ocr даёт битый ToUnicode,
    # а force_ocr на serve валит контейнер — двойной прогон дороже.
    if is_pdf and needs_ocr(filename):
        result = convert_via_lib(filename, data)
    else:
        try:
            result = convert_via_serve(filename, data)
        except Exception:
            result = convert_via_lib(filename, data)
    if on_progress:
        on_progress(1, 1)
    return result
