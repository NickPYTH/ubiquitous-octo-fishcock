from pathlib import Path

from django.conf import settings
from django.http import JsonResponse
from ninja import File, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile

from apps.rag.models import Analysis, Document
from apps.rag.schemas import AnalysisOut, DocumentOut
from apps.rag.services.pgsearch import active_reference
from apps.rag.services.pipeline import create_document
from apps.rag.tasks import analyze_document, pipeline_document
from apps.users.auth import RevocableJWTAuth

router = Router(tags=["rag"])
jwt_auth = RevocableJWTAuth()
ALLOWED_SUFFIXES = {".pdf", ".docx"}


def assert_xhr(request) -> None:
    if request.headers.get("X-Requested-With") != "XMLHttpRequest":
        raise HttpError(403, "Запрос отклонён")


def json_error(detail: str, status: int) -> JsonResponse:
    return JsonResponse({"detail": detail}, status=status, json_dumps_params={"ensure_ascii": False})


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


@router.post("/reference", auth=jwt_auth)
def upload_reference(request, file: UploadedFile = File(...)):
    assert_xhr(request)
    filename, data = read_upload(file)
    document = create_document(Document.Kind.REFERENCE, filename, data, request.auth)
    Document.objects.filter(kind=Document.Kind.REFERENCE).exclude(pk=document.pk).delete()
    pipeline_document.delay(document.pk)
    return {
        "detail": "Эталон принят, индексация запущена",
        "document": DocumentOut.from_orm(document).model_dump(),
    }


@router.post("/analyze", auth=jwt_auth)
def upload_analyze(request, file: UploadedFile = File(...)):
    assert_xhr(request)
    filename, data = read_upload(file)
    reference = active_reference()
    if reference is None:
        return json_error("Сначала загрузите эталон через /api/rag/reference", 422)
    document = create_document(Document.Kind.TARGET, filename, data, request.auth)
    analysis = Analysis.objects.create(
        target=document,
        reference=reference,
        created_by=request.auth,
        status=Analysis.Status.PENDING,
    )
    analyze_document.delay(analysis.pk)
    return {
        "detail": "Документ принят, анализ запущен",
        "document": DocumentOut.from_orm(document).model_dump(),
        "analysis": AnalysisOut.from_orm(analysis).model_dump(),
    }


@router.get("/documents", auth=jwt_auth)
def list_documents(request, kind: str | None = None):
    qs = Document.objects.all()
    if kind:
        if kind not in Document.Kind.values:
            raise HttpError(422, "Некорректный kind")
        qs = qs.filter(kind=kind)
    return [DocumentOut.from_orm(item).model_dump() for item in qs[:100]]


@router.get("/analyze/{analysis_id}", auth=jwt_auth)
def get_analysis(request, analysis_id: int):
    try:
        analysis = Analysis.objects.select_related("target", "reference").get(pk=analysis_id)
    except Analysis.DoesNotExist:
        raise HttpError(404, "Анализ не найден")
    return AnalysisOut.from_orm(analysis).model_dump()
