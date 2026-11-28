import hashlib
from time import monotonic

from celery.result import AsyncResult
from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from apps.rag.models import Chunk, Document
from apps.rag.schemas import GapProfile
from apps.rag.services.chunking import convert_document
from apps.rag.services.embeddings import embed_texts_parallel
from apps.rag.services.pgsearch import update_chunk_search_vectors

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


def revoke_task(document: Document) -> None:
    task_id = (document.celery_task_id or "").strip()
    if task_id:
        AsyncResult(task_id).revoke(terminate=True)


def replace_other_references(keep_id: int, json_only: bool = False) -> None:
    qs = Document.objects.filter(kind=Document.Kind.REFERENCE).exclude(pk=keep_id)
    qs = qs.filter(original_name__iendswith=".json") if json_only else qs.exclude(original_name__iendswith=".json")
    others = list(qs)
    for item in others:
        revoke_task(item)
    if others:
        Document.objects.filter(pk__in=[item.pk for item in others]).delete()


def enqueue_pipeline(document: Document) -> Document:
    from apps.rag.tasks import pipeline_document

    result = pipeline_document.delay(document.pk)
    document.celery_task_id = result.id
    document.save(update_fields=["celery_task_id", "updated_at"])
    return document


def activate_json_profile(filename: str, data: bytes) -> Document:
    profile = GapProfile.from_bytes(data)
    document = create_document(Document.Kind.REFERENCE, filename, data)
    replace_other_references(document.pk, json_only=True)
    document.structure = profile.model_dump(mode="python")
    document.status = Document.Status.READY
    document.chunk_count = 0
    document.error = ""
    document.save(update_fields=["structure", "status", "chunk_count", "error", "updated_at"])
    return document


def activate_reference_file(filename: str, data: bytes) -> tuple[Document, str]:
    """Активирует PDF/DOCX-эталон: reuse или новая индексация. Возвращает (doc, detail)."""
    digest = content_sha256(data)
    reusable = find_reusable_document(Document.Kind.REFERENCE, digest)
    if reusable is not None:
        replace_other_references(reusable.pk, json_only=False)
        detail = (
            "Эталон уже проиндексирован"
            if reusable.status == Document.Status.READY
            else "Эталон уже в очереди индексации"
        )
        return reusable, detail

    document = create_document(Document.Kind.REFERENCE, filename, data)
    replace_other_references(document.pk, json_only=False)
    enqueue_pipeline(document)
    return document, "Эталон принят, индексация запущена"


def _progress_saver(document_id: int):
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

    return on_progress


def run_pipeline(document_id: int) -> Document:
    document = Document.objects.get(pk=document_id)
    document.status = Document.Status.PROCESSING
    document.error = ""
    document.pages_done = 0
    document.pages_total = 0
    document.save(update_fields=["status", "error", "pages_done", "pages_total", "updated_at"])

    try:
        converted = convert_document(
            document.original_name,
            document.file.read(),
            on_progress=_progress_saver(document_id),
        )
        if not converted.chunks:
            raise ValueError("Не удалось получить чанки из файла")

        vectors = embed_texts_parallel([item.text for item in converted.chunks])
        if vectors and len(vectors[0]) != settings.EMBEDDING_DIM:
            raise RuntimeError(
                f"Размерность эмбеддинга {len(vectors[0])} != EMBEDDING_DIM={settings.EMBEDDING_DIM}"
            )

        with transaction.atomic():
            document.chunks.all().delete()
            rows = [
                Chunk(
                    document=document,
                    ordinal=index,
                    text=item.text,
                    section_path=(item.section_path or "")[:512],
                    embedding=vector,
                )
                for index, (item, vector) in enumerate(zip(converted.chunks, vectors, strict=True))
            ]
            Chunk.objects.bulk_create(rows)
            document.chunk_count = len(rows)
            document.structure = converted.structure.model_dump()
            document.status = Document.Status.READY
            document.error = ""
            document.save(update_fields=["chunk_count", "structure", "status", "error", "updated_at"])

        update_chunk_search_vectors(document.pk)
    except Exception as exc:
        document.status = Document.Status.FAILED
        document.error = str(exc) or "Ошибка индексации документа"
        document.save(update_fields=["status", "error", "updated_at"])
        raise
    return document
