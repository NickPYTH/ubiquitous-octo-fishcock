from django.core.files.base import ContentFile
from django.db import transaction

from apps.rag.models import Chunk, Document
from apps.rag.services.chunking import file_to_chunks
from apps.rag.services.embeddings import embed_texts

BATCH_SIZE = 32


def create_document(kind: str, filename: str, data: bytes, user=None) -> Document:
    document = Document(
        kind=kind,
        title=filename,
        original_name=filename,
        uploaded_by=user,
        status=Document.Status.PENDING,
    )
    document.file.save(filename, ContentFile(data), save=True)
    return document


def run_pipeline(document_id: int) -> Document:
    document = Document.objects.get(pk=document_id)
    document.status = Document.Status.PROCESSING
    document.error = ""
    document.save(update_fields=["status", "error", "updated_at"])
    try:
        chunks = file_to_chunks(document.original_name, document.file.read())
        if not chunks:
            raise ValueError("Не удалось получить чанки из файла")
        with transaction.atomic():
            document.chunks.all().delete()
            rows: list[Chunk] = []
            for offset in range(0, len(chunks), BATCH_SIZE):
                batch = chunks[offset : offset + BATCH_SIZE]
                vectors = embed_texts(batch)
                for i, (text, vector) in enumerate(zip(batch, vectors, strict=True)):
                    rows.append(Chunk(document=document, ordinal=offset + i, text=text, embedding=vector))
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
