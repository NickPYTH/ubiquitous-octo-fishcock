from io import BytesIO
from pathlib import Path
import json
import time

import pymupdf
from django.conf import settings
from docx import Document as DocxDocument

# #region agent log
DEBUG_LOG_PATH = "/Volumes/JETBRAINS_DISK/PycharmProjects/ubiquitous-octo-fishcock/.cursor/debug-ad8102.log"
DEBUG_INGEST = "http://127.0.0.1:7300/ingest/e0de6809-5136-4574-a3f8-d66a397323cf"


def agent_log(hypothesis_id: str, location: str, message: str, data: dict | None = None) -> None:
    payload = {
        "sessionId": "ad8102",
        "runId": "post-fix",
        "hypothesisId": hypothesis_id,
        "location": location,
        "message": message,
        "data": data or {},
        "timestamp": int(time.time() * 1000),
    }
    line = json.dumps(payload, ensure_ascii=False) + "\n"
    try:
        with open(DEBUG_LOG_PATH, "a", encoding="utf-8") as fh:
            fh.write(line)
    except OSError:
        try:
            import urllib.request

            req = urllib.request.Request(
                DEBUG_INGEST,
                data=line.encode("utf-8"),
                headers={"Content-Type": "application/json", "X-Debug-Session-Id": "ad8102"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=2).read()
        except Exception:
            fallback = Path("/Volumes/JETBRAINS_DISK/PycharmProjects/ubiquitous-octo-fishcock/backend/.debug-ad8102.log")
            try:
                fallback.open("a", encoding="utf-8").write(line)
            except OSError:
                pass


# #endregion


def extract_text(filename: str, data: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    # #region agent log
    agent_log("D", "chunking.py:extract_text", "extract_text entry", {"filename": filename, "suffix": suffix, "bytes": len(data)})
    # #endregion
    if suffix == ".pdf":
        return extract_pdf(data)
    if suffix == ".docx":
        return extract_docx(data)
    raise ValueError("Поддерживаются только PDF и DOCX")


def split_text(text: str) -> list[str]:
    size = settings.RAG_CHUNK_SIZE
    overlap = settings.RAG_CHUNK_OVERLAP
    cleaned = " ".join(text.replace("\r\n", "\n").split())
    if not cleaned:
        # #region agent log
        agent_log("C", "chunking.py:split_text", "empty cleaned text", {"size": size, "overlap": overlap})
        # #endregion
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
    # #region agent log
    agent_log(
        "C",
        "chunking.py:split_text",
        "split done",
        {
            "text_len": length,
            "chunk_count": len(chunks),
            "first_len": len(chunks[0]) if chunks else 0,
            "last_len": len(chunks[-1]) if chunks else 0,
            "size": size,
            "overlap": overlap,
        },
    )
    # #endregion
    return chunks


def file_to_chunks(filename: str, data: bytes) -> list[str]:
    return split_text(extract_text(filename, data))


def cyr_ratio(text: str) -> float:
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return 0.0
    cyr = sum(1 for ch in letters if "А" <= ch <= "я" or ch in "ёЁ")
    return cyr / len(letters)


def readable_ru_text(text: str) -> bool:
    return bool(text.strip()) and cyr_ratio(text) >= 0.25


def extract_pdf(data: bytes) -> str:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        # #region agent log
        agent_log("B", "chunking.py:extract_pdf", "open failed", {"error": str(exc)})
        # #endregion
        raise ValueError("Не удалось прочитать PDF") from exc
    try:
        page_count = doc.page_count
        text = "\n".join(page.get_text("text") for page in doc).strip()
    finally:
        doc.close()
    ratio = cyr_ratio(text)
    # #region agent log
    agent_log(
        "A",
        "chunking.py:extract_pdf",
        "extract result",
        {"page_count": page_count, "text_len": len(text), "cyr_ratio": round(ratio, 4), "preview": text[:180]},
    )
    # #endregion
    if readable_ru_text(text):
        return text
    # #region agent log
    agent_log("A", "chunking.py:extract_pdf", "fallback to OCR", {"cyr_ratio": round(ratio, 4), "page_count": page_count})
    # #endregion
    return extract_pdf_ocr(data)


def extract_pdf_ocr(data: bytes) -> str:
    try:
        import numpy as np
        import easyocr
    except ImportError as exc:
        raise ValueError(
            "Текст PDF с битой кодировкой. Установите easyocr или tesseract (rus) для OCR"
        ) from exc

    model_dir = Path(settings.BASE_DIR) / ".easyocr" / "model"
    user_dir = Path(settings.BASE_DIR) / ".easyocr" / "user"
    model_dir.mkdir(parents=True, exist_ok=True)
    user_dir.mkdir(parents=True, exist_ok=True)
    reader = easyocr.Reader(
        ["ru", "en"],
        gpu=False,
        verbose=False,
        model_storage_directory=str(model_dir),
        user_network_directory=str(user_dir),
    )
    doc = pymupdf.open(stream=data, filetype="pdf")
    parts: list[str] = []
    try:
        matrix = pymupdf.Matrix(2, 2)
        for index, page in enumerate(doc):
            pix = page.get_pixmap(matrix=matrix)
            img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
            if pix.n == 4:
                img = img[:, :, :3]
            lines = reader.readtext(img, detail=0, paragraph=True)
            page_text = "\n".join(lines).strip()
            if page_text:
                parts.append(page_text)
            # #region agent log
            if index < 2 or index == doc.page_count - 1:
                agent_log(
                    "A",
                    "chunking.py:extract_pdf_ocr",
                    "page ocr",
                    {"page": index, "len": len(page_text), "cyr_ratio": round(cyr_ratio(page_text), 4)},
                )
            # #endregion
    finally:
        doc.close()
    text = "\n".join(parts).strip()
    # #region agent log
    agent_log(
        "A",
        "chunking.py:extract_pdf_ocr",
        "ocr done",
        {"text_len": len(text), "cyr_ratio": round(cyr_ratio(text), 4), "preview": text[:180]},
    )
    # #endregion
    if not readable_ru_text(text):
        raise ValueError("OCR не смог извлечь читаемый русский текст из PDF")
    return text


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
