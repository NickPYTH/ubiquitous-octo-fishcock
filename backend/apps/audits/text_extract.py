import io
import zipfile
from xml.etree import ElementTree as ET

MAX_EXTRACTED_CHARS = 500_000
WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def extract_text(data: bytes, extension: str) -> str:
    try:
        if extension == ".docx":
            text = _docx_text(data)
        elif extension == ".pdf":
            text = _pdf_text(data)
        else:
            text = ""
    except Exception:
        return ""
    return text[:MAX_EXTRACTED_CHARS]


def _docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    paragraphs = []
    for paragraph in root.iter(WORD_NS + "p"):
        line = "".join((node.text or "") for node in paragraph.iter(WORD_NS + "t")).strip()
        if line:
            paragraphs.append(line)
    return "\n".join(paragraphs)


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return "\n".join(pages)
