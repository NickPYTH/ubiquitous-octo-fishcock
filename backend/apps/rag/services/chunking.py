from collections.abc import Callable
from io import BytesIO
from pathlib import Path
from threading import Lock

import pymupdf
from django.conf import settings
from docx import Document as DocxDocument

ProgressCallback = Callable[[int, int], None]

_ocr_reader = None
_ocr_lock = Lock()


def get_ocr_reader():
    global _ocr_reader
    if _ocr_reader is not None:
        return _ocr_reader
    with _ocr_lock:
        if _ocr_reader is not None:
            return _ocr_reader
        try:
            import easyocr
        except ImportError as exc:
            raise ValueError(
                "Текст PDF с битой кодировкой. Установите easyocr для OCR"
            ) from exc
        root = Path(settings.BASE_DIR) / ".easyocr"
        model_dir = root / "model"
        user_dir = root / "user"
        model_dir.mkdir(parents=True, exist_ok=True)
        user_dir.mkdir(parents=True, exist_ok=True)
        _ocr_reader = easyocr.Reader(
            ["ru", "en"],
            gpu=False,
            verbose=False,
            model_storage_directory=str(model_dir),
            user_network_directory=str(user_dir),
        )
        return _ocr_reader


def cyr_ratio(text: str) -> float:
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return 0.0
    cyr = sum(1 for ch in letters if "А" <= ch <= "я" or ch in "ёЁ")
    return cyr / len(letters)


def readable_ru_text(text: str) -> bool:
    return bool(text.strip()) and cyr_ratio(text) >= 0.25


def extract_docx(data: bytes) -> str:
    try:
        document = DocxDocument(BytesIO(data))
    except Exception as exc:
        raise ValueError("Не удалось прочитать DOCX") from exc
    parts = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    text = "\n".join(parts).strip()
    if not text:
        raise ValueError("В DOCX нет извлекаемого текста")
    return text


def extract_pdf_ocr(data: bytes, on_progress: ProgressCallback | None = None) -> str:
    import numpy as np

    reader = get_ocr_reader()
    doc = pymupdf.open(stream=data, filetype="pdf")
    parts: list[str] = []
    try:
        total = doc.page_count
        if on_progress:
            on_progress(0, total)
        scale = max(float(settings.RAG_OCR_SCALE), 1.0)
        matrix = pymupdf.Matrix(scale, scale)
        for index, page in enumerate(doc):
            pix = page.get_pixmap(matrix=matrix)
            img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
            if pix.n == 4:
                img = img[:, :, :3]
            page_text = "\n".join(reader.readtext(img, detail=0, paragraph=True)).strip()
            if page_text:
                parts.append(page_text)
            if on_progress:
                on_progress(index + 1, total)
    finally:
        doc.close()
    text = "\n".join(parts).strip()
    if not readable_ru_text(text):
        raise ValueError("OCR не смог извлечь читаемый русский текст из PDF")
    return text


def extract_pdf(data: bytes, on_progress: ProgressCallback | None = None) -> str:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise ValueError("Не удалось прочитать PDF") from exc
    try:
        total = doc.page_count
        if on_progress:
            on_progress(0, total)
        text = "\n".join(page.get_text("text") for page in doc).strip()
    finally:
        doc.close()
    if readable_ru_text(text):
        if on_progress:
            on_progress(total, total)
        return text
    return extract_pdf_ocr(data, on_progress=on_progress)


def extract_text(filename: str, data: bytes, on_progress: ProgressCallback | None = None) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        return extract_pdf(data, on_progress=on_progress)
    if suffix == ".docx":
        text = extract_docx(data)
        if on_progress:
            on_progress(1, 1)
        return text
    raise ValueError("Поддерживаются только PDF и DOCX")


def split_text(text: str) -> list[str]:
    size = settings.RAG_CHUNK_SIZE
    overlap = settings.RAG_CHUNK_OVERLAP
    cleaned = " ".join(text.replace("\r\n", "\n").split())
    if not cleaned:
        return []
    chunks: list[str] = []
    start = 0
    length = len(cleaned)
    while start < length:
        end = min(start + size, length)
        if end < length:
            cut = cleaned.rfind(". ", start, end)
            if cut <= start + size // 3:
                cut = cleaned.rfind(" ", start, end)
            if cut > start + size // 3:
                end = cut + 1
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= length:
            break
        start = max(end - overlap, start + 1)
    return chunks


def file_to_chunks(
    filename: str,
    data: bytes,
    on_progress: ProgressCallback | None = None,
) -> list[str]:
    return split_text(extract_text(filename, data, on_progress=on_progress))
