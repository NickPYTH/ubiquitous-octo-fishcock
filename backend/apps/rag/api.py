from pathlib import Path

from celery.result import AsyncResult
from django.conf import settings
from django.http import JsonResponse
from ninja import File, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile

from apps.rag.models import Analysis, Document
from apps.rag.schemas import AnalysisOut, DocumentOut
from apps.rag.services.pgsearch import active_reference
from apps.rag.services.pipeline import content_sha256, create_document, find_reusable_document
from apps.rag.tasks import analyze_document, pipeline_document

router = Router(tags=["rag"], auth=None)
ALLOWED_SUFFIXES = {".pdf", ".docx"}


def json_error(detail: str, status: int) -> JsonResponse:
    return JsonResponse({"detail": detail}, status=status, json_dumps_params={"ensure_ascii": False})


def dump_document(document: Document) -> dict:
    return DocumentOut.from_orm(document).model_dump()


def dump_analysis(analysis: Analysis) -> dict:
    return AnalysisOut.from_orm(analysis).model_dump()


def read_upload(uploaded: UploadedFile) -> tuple[str, bytes]:
    filename = Path(uploaded.name or "").name
    if not filename:
        raise HttpError(422, "Нужно указать имя файла")
    if Path(filename).suffix.lower() not in ALLOWED_SUFFIXES:
        raise HttpError(422, "Поддерживаются только PDF и DOCX")
    data = uploaded.read(settings.RAG_MAX_UPLOAD_BYTES + 1)
    if not data:
        raise HttpError(422, "Файл пустой")
    if len(data) > settings.RAG_MAX_UPLOAD_BYTES:
        raise HttpError(422, "Файл слишком большой")
    return filename, data


def revoke_task(document: Document) -> None:
    task_id = (document.celery_task_id or "").strip()
    if task_id:
        AsyncResult(task_id).revoke(terminate=True)


def replace_other_references(keep_id: int) -> None:
    others = list(Document.objects.filter(kind=Document.Kind.REFERENCE).exclude(pk=keep_id))
    for item in others:
        revoke_task(item)
    Document.objects.filter(pk__in=[item.pk for item in others]).delete()


def enqueue_pipeline(document: Document) -> Document:
    result = pipeline_document.delay(document.pk)
    document.celery_task_id = result.id
    document.save(update_fields=["celery_task_id", "updated_at"])
    return document


@router.post("/reference")
def upload_reference(request, file: UploadedFile = File(...)):
    filename, data = read_upload(file)
    reusable = find_reusable_document(Document.Kind.REFERENCE, content_sha256(data))
    if reusable is not None:
        replace_other_references(reusable.pk)
        detail = (
            "Эталон уже проиндексирован"
            if reusable.status == Document.Status.READY
            else "Эталон уже в очереди индексации"
        )
        return {"detail": detail, "document": dump_document(reusable)}

    document = create_document(Document.Kind.REFERENCE, filename, data)
    replace_other_references(document.pk)
    enqueue_pipeline(document)
    return {"detail": "Эталон принят, индексация запущена", "document": dump_document(document)}


@router.post("/analyze")
def upload_analyze(request, file: UploadedFile = File(...)):
    filename, data = read_upload(file)
    reference = active_reference()
    if reference is None:
        return json_error("Сначала загрузите эталон через /api/rag/reference", 422)

    digest = content_sha256(data)
    reusable = (
        Document.objects.filter(
            kind=Document.Kind.TARGET,
            content_hash=digest,
            status=Document.Status.READY,
        )
        .order_by("-created_at")
        .first()
    )
    document = reusable or create_document(Document.Kind.TARGET, filename, data)
    analysis = Analysis.objects.create(target=document, reference=reference, status=Analysis.Status.PENDING)
    analyze_document.delay(analysis.pk)
    return {
        "detail": "Документ принят, анализ запущен",
        "document": dump_document(document),
        "analysis": dump_analysis(analysis),
    }


@router.get("/documents")
def list_documents(request, kind: str | None = None):
    qs = Document.objects.all()
    if kind:
        if kind not in Document.Kind.values:
            raise HttpError(422, "Некорректный kind")
        qs = qs.filter(kind=kind)
    return [dump_document(item) for item in qs[:100]]


@router.get("/analyze/{analysis_id}")
def get_analysis(request, analysis_id: int):
    try:
        analysis = Analysis.objects.select_related("target", "reference").get(pk=analysis_id)
    except Analysis.DoesNotExist:
        raise HttpError(404, "Анализ не найден")
    return dump_analysis(analysis)
