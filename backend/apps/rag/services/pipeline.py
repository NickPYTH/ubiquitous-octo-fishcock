import hashlib
from time import monotonic

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from apps.rag.models import Chunk, Document
from apps.rag.services.chunking import file_to_chunks
from apps.rag.services.embeddings import embed_texts

BATCH_SIZE = 4
PROGRESS_MIN_INTERVAL_SEC = 1.0


def content_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def create_document(kind: str, filename: str, data: bytes, user=None) -> Document:
    document = Document(
        kind=kind,
        title=filename,
        original_name=filename,
        content_hash=content_sha256(data),
        uploaded_by=user,
        status=Document.Status.PENDING,
    )
    document.file.save(filename, ContentFile(data), save=True)
    return document


def find_reusable_document(kind: str, content_hash: str) -> Document | None:
    if not content_hash:
        return None
    return (
        Document.objects.filter(kind=kind, content_hash=content_hash)
        .exclude(status=Document.Status.FAILED)
        .order_by("-created_at")
        .first()
    )


def run_pipeline(document_id: int) -> Document:
    document = Document.objects.get(pk=document_id)
    document.status = Document.Status.PROCESSING
    document.error = ""
    document.pages_done = 0
    document.pages_total = 0
    document.save(update_fields=["status", "error", "pages_done", "pages_total", "updated_at"])

    last_saved = 0.0

    def on_progress(done: int, total: int) -> None:
        nonlocal last_saved
        now = monotonic()
        if done < total and now - last_saved < PROGRESS_MIN_INTERVAL_SEC:
            return
        last_saved = now
        Document.objects.filter(pk=document_id).update(
            pages_done=done,
            pages_total=total,
            updated_at=timezone.now(),
        )

    try:
        chunks = file_to_chunks(document.original_name, document.file.read(), on_progress=on_progress)
        if not chunks:
            raise ValueError("Не удалось получить чанки из файла")
        with transaction.atomic():
            document.chunks.all().delete()
            rows: list[Chunk] = []
            for offset in range(0, len(chunks), BATCH_SIZE):
                batch = chunks[offset : offset + BATCH_SIZE]
                vectors = embed_texts(batch)
                for i, (text, vector) in enumerate(zip(batch, vectors, strict=True)):
                    rows.append(
                        Chunk(document=document, ordinal=offset + i, text=text, embedding=vector)
                    )
            Chunk.objects.bulk_create(rows)
            document.chunk_count = len(rows)
            document.status = Document.Status.READY
            document.error = ""
            document.save(update_fields=["chunk_count", "status", "error", "updated_at"])
    except Exception as exc:
        document.status = Document.Status.FAILED
        document.error = str(exc) or "Ошибка индексации документа"
        document.save(update_fields=["status", "error", "updated_at"])
        raise
    return document
