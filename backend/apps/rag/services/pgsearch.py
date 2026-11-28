import logging
from collections import defaultdict
from collections.abc import Sequence
from heapq import nlargest
from operator import itemgetter
from typing import NamedTuple

import httpx
from django.conf import settings
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db.models import F, QuerySet
from pgvector.django import CosineDistance

from apps.rag.models import Chunk, Document
from apps.rag.schemas import Requirement, TeiRerankResponse
from apps.rag.services.embeddings import embed_text

logger = logging.getLogger(__name__)

RRF_K = 60
CANDIDATE_MULTIPLIER = 4
RERANK_TIMEOUT_SEC = 60.0


class ScoredChunk(NamedTuple):
    chunk: Chunk
    score: float


def active_reference() -> Document | None:
    return (
        Document.objects.filter(kind=Document.Kind.REFERENCE, status=Document.Status.READY)
        .exclude(original_name__iendswith=".json")
        .order_by("-updated_at")
        .first()
    )


def _ready_chunks(document_id: int) -> QuerySet[Chunk]:
    return Chunk.objects.filter(document_id=document_id, document__status=Document.Status.READY)


def rrf_fuse(*rankings: Sequence[int], k: int = RRF_K) -> dict[int, float]:
    scores: dict[int, float] = defaultdict(float)
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, start=1):
            scores[doc_id] += 1.0 / (k + rank)
    return scores


def vector_hits(query: str, document_id: int, limit: int) -> list[ScoredChunk]:
    vector = embed_text(query)
    max_distance = float(settings.RAG_MAX_DISTANCE)
    qs = (
        _ready_chunks(document_id)
        .annotate(distance=CosineDistance("embedding", vector))
        .filter(distance__lte=max_distance)
        .order_by("distance")[:limit]
    )
    return [ScoredChunk(chunk=chunk, score=float(chunk.distance)) for chunk in qs]


def fts_hits(query: str, document_id: int, limit: int) -> list[ScoredChunk]:
    search_query = SearchQuery(query, config="simple", search_type="plain")
    qs = (
        _ready_chunks(document_id)
        .annotate(rank=SearchRank(F("search_vector"), search_query))
        .filter(search_vector=search_query)
        .order_by("-rank")[:limit]
    )
    return [ScoredChunk(chunk=chunk, score=float(chunk.rank or 0.0)) for chunk in qs]


def tei_rerank(query: str, texts: list[str]) -> list[float]:
    base = settings.RERANK_URL.strip().rstrip("/")
    if not base or not texts:
        return []
    response = httpx.post(
        f"{base}/rerank",
        json={"query": query, "texts": texts},
        timeout=RERANK_TIMEOUT_SEC,
    )
    response.raise_for_status()
    return TeiRerankResponse.model_validate(response.json()).aligned(len(texts))


def hybrid_search(query: str, document_id: int, top_k: int | None = None) -> list[ScoredChunk]:
    limit = top_k or settings.RAG_TOP_K
    fetch = max(limit * CANDIDATE_MULTIPLIER, limit)

    vector_rows = vector_hits(query, document_id, fetch)
    try:
        fts_rows = fts_hits(query, document_id, fetch)
    except Exception:
        logger.warning("FTS unavailable for document_id=%s", document_id, exc_info=True)
        fts_rows = []

    if not vector_rows and not fts_rows:
        return []

    fused = rrf_fuse(
        [hit.chunk.pk for hit in vector_rows],
        [hit.chunk.pk for hit in fts_rows],
    )
    by_id = {hit.chunk.pk: hit.chunk for hit in vector_rows}
    by_id.update({hit.chunk.pk: hit.chunk for hit in fts_rows})

    candidates = [
        ScoredChunk(chunk=by_id[doc_id], score=score)
        for doc_id, score in nlargest(fetch, fused.items(), key=itemgetter(1))
        if doc_id in by_id
    ]

    try:
        scores = tei_rerank(query, [hit.chunk.text for hit in candidates])
    except (httpx.HTTPError, httpx.RequestError) as exc:
        logger.warning("Rerank unavailable for document_id=%s: %s", document_id, exc)
        scores = []

    if scores and len(scores) == len(candidates):
        reranked = [
            ScoredChunk(chunk=hit.chunk, score=float(score))
            for hit, score in zip(candidates, scores, strict=True)
        ]
        return nlargest(limit, reranked, key=itemgetter(1))
    return candidates[:limit]


def _requirement_queries(requirement: Requirement) -> list[str]:
    queries = [q.strip() for q in requirement.search_queries if isinstance(q, str) and q.strip()]
    limit = int(settings.RAG_REQUIREMENT_QUERY_LIMIT)
    if queries:
        return queries[:limit]
    text = (requirement.text or "").strip()
    return [text] if text else []


def search_for_requirement(requirement: Requirement, document_id: int) -> list[ScoredChunk]:
    top_k = int(settings.RAG_RERANK_TOP_K)
    best: dict[int, ScoredChunk] = {}
    for query in _requirement_queries(requirement):
        for hit in hybrid_search(query, document_id, top_k):
            prev = best.get(hit.chunk.pk)
            if prev is None or hit.score > prev.score:
                best[hit.chunk.pk] = hit
    return nlargest(top_k, best.values(), key=itemgetter(1))


def update_chunk_search_vectors(document_id: int) -> None:
    Chunk.objects.filter(document_id=document_id).update(search_vector=SearchVector("text", config="simple"))
