from django.conf import settings
from pgvector.django import CosineDistance

from apps.rag.models import Chunk, Document
from apps.rag.services.embeddings import embed_text


def search_chunks(query: str, document_id: int) -> list[tuple[Chunk, float]]:
    vector = embed_text(query)
    qs = (
        Chunk.objects.filter(document_id=document_id, document__status=Document.Status.READY)
        .annotate(distance=CosineDistance("embedding", vector))
        .order_by("distance")[: settings.RAG_TOP_K]
    )
    return [(chunk, float(chunk.distance)) for chunk in qs]


def active_reference() -> Document | None:
    return (
        Document.objects.filter(kind=Document.Kind.REFERENCE, status=Document.Status.READY)
        .order_by("-updated_at")
        .first()
    )
