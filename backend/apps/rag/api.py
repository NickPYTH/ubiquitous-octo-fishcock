from http import HTTPStatus

from ninja import File, Query, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile
from ninja.responses import Status
from pydantic import ValidationError

from apps.rag.models import Analysis, Document
from apps.rag.schemas import (
    AnalysisListOut,
    AnalysisOut,
    AnalyzeUploadOut,
    ChatIn,
    ChatMessageOut,
    ChunkOut,
    DocumentKind,
    DocumentOut,
    ErrorOut,
    ReferenceUploadOut,
    UploadKind,
    UploadedPayload,
)
from apps.rag.services.analysis_chat import ask, list_messages
from apps.rag.services.analyze import load_profile
from apps.rag.services.pgsearch import active_reference
from apps.rag.services.pipeline import (
    activate_json_profile,
    activate_reference_file,
    content_sha256,
    create_document,
    find_reusable_document,
)
from apps.rag.tasks import analyze_document

router = Router(tags=["rag"], auth=None)


@router.post(
    "/reference",
    response={
        HTTPStatus.OK: ReferenceUploadOut,
        HTTPStatus.UNPROCESSABLE_ENTITY: ErrorOut,
    },
)
def upload_reference(request, file: UploadedFile = File(...)):
    try:
        kind = UploadKind.PROFILE if (file.name or "").lower().endswith(".json") else UploadKind.DOCUMENT
        payload = UploadedPayload.from_upload(file, kind)
        if kind == UploadKind.PROFILE:
            document = activate_json_profile(payload.filename, payload.data)
            return Status(
                HTTPStatus.OK,
                ReferenceUploadOut(
                    detail="Профиль GAP активирован",
                    document=DocumentOut.model_validate(document),
                    profile=(document.structure or {}).get("profile"),
                ),
            )
        document, detail = activate_reference_file(payload.filename, payload.data)
        return Status(
            HTTPStatus.OK,
            ReferenceUploadOut(detail=detail, document=DocumentOut.model_validate(document)),
        )
    except ValidationError as exc:
        detail = "; ".join(err.get("msg", "Ошибка валидации") for err in exc.errors())
        return Status(HTTPStatus.UNPROCESSABLE_ENTITY, ErrorOut(detail=detail))
    except ValueError as exc:
        return Status(HTTPStatus.UNPROCESSABLE_ENTITY, ErrorOut(detail=str(exc) or "Ошибка валидации"))


@router.post(
    "/analyze",
    response={
        HTTPStatus.OK: AnalyzeUploadOut,
        HTTPStatus.UNPROCESSABLE_ENTITY: ErrorOut,
    },
)
def upload_analyze(request, file: UploadedFile = File(...)):
    try:
        payload = UploadedPayload.from_upload(file, UploadKind.DOCUMENT)
    except ValidationError as exc:
        detail = "; ".join(err.get("msg", "Ошибка валидации") for err in exc.errors())
        return Status(HTTPStatus.UNPROCESSABLE_ENTITY, ErrorOut(detail=detail))
    except ValueError as exc:
        return Status(HTTPStatus.UNPROCESSABLE_ENTITY, ErrorOut(detail=str(exc) or "Ошибка валидации"))

    profile = load_profile()
    digest = content_sha256(payload.data)
    reusable = find_reusable_document(Document.Kind.TARGET, digest)
    document = (
        reusable
        if reusable is not None and reusable.status == Document.Status.READY
        else create_document(Document.Kind.TARGET, payload.filename, payload.data)
    )
    analysis = Analysis.objects.create(
        target=document,
        reference=active_reference(),
        status=Analysis.Status.PENDING,
    )
    analyze_document.delay(analysis.pk)
    return Status(
        HTTPStatus.OK,
        AnalyzeUploadOut(
            detail=f"Анализ запущен (профиль: {profile.profile})",
            document=DocumentOut.model_validate(document),
            analysis=AnalysisOut.model_validate(analysis),
        ),
    )


@router.get("/documents/{document_id}/chunks", response=list[ChunkOut])
def list_document_chunks(request, document_id: int):
    document = Document.objects.filter(pk=document_id).first()
    if document is None:
        raise HttpError(404, "Документ не найден")
    return [
        ChunkOut(ordinal=chunk.ordinal, section_path=chunk.section_path, text=chunk.text)
        for chunk in document.chunks.order_by("ordinal")[:500]
    ]


@router.get(
    "/documents",
    response={
        HTTPStatus.OK: list[DocumentOut],
        HTTPStatus.UNPROCESSABLE_ENTITY: ErrorOut,
    },
)
def list_documents(request, kind: DocumentKind | None = Query(None)):
    qs = Document.objects.all()
    if kind is not None:
        qs = qs.filter(kind=kind.value)
    return Status(HTTPStatus.OK, [DocumentOut.model_validate(item) for item in qs[:100]])


def analysis_list_item(analysis: Analysis) -> AnalysisListOut:
    report = analysis.report if isinstance(analysis.report, dict) else {}
    summary = report.get("summary") if isinstance(report.get("summary"), dict) else {}
    return AnalysisListOut(
        id=analysis.pk,
        status=analysis.status,
        error=analysis.error,
        target_id=analysis.target_id,
        target_name=analysis.target.original_name,
        reference_id=analysis.reference_id,
        summary=summary,
        early_exit=bool(report.get("early_exit")),
        early_reason=str(report.get("early_reason") or ""),
        created_at=analysis.created_at,
        updated_at=analysis.updated_at,
    )


@router.get("/analyze", response=list[AnalysisListOut])
def list_analyses(request):
    queryset = Analysis.objects.select_related("target").order_by("-created_at")
    return [analysis_list_item(item) for item in queryset[:100]]


def _analysis_or_404(analysis_id: int) -> Analysis:
    analysis = Analysis.objects.select_related("target").filter(pk=analysis_id).first()
    if analysis is None:
        raise HttpError(404, "Анализ не найден")
    return analysis


@router.get("/analyze/{analysis_id}/chat", response=list[ChatMessageOut])
def list_analysis_chat(request, analysis_id: int):
    return list_messages(_analysis_or_404(analysis_id))


@router.post(
    "/analyze/{analysis_id}/chat",
    response={
        HTTPStatus.OK: list[ChatMessageOut],
        HTTPStatus.UNPROCESSABLE_ENTITY: ErrorOut,
        HTTPStatus.BAD_GATEWAY: ErrorOut,
    },
)
def post_analysis_chat(request, analysis_id: int, payload: ChatIn):
    analysis = _analysis_or_404(analysis_id)
    try:
        messages = ask(analysis, payload.message)
    except ValueError as exc:
        return Status(HTTPStatus.UNPROCESSABLE_ENTITY, ErrorOut(detail=str(exc)))
    except RuntimeError as exc:
        return Status(HTTPStatus.BAD_GATEWAY, ErrorOut(detail=str(exc)))
    return Status(HTTPStatus.OK, [ChatMessageOut.model_validate(item) for item in messages])


@router.get(
    "/analyze/{analysis_id}",
    response={
        HTTPStatus.OK: AnalysisOut,
        HTTPStatus.NOT_FOUND: ErrorOut,
    },
)
def get_analysis(request, analysis_id: int):
    analysis = Analysis.objects.select_related("target", "reference").filter(pk=analysis_id).first()
    if analysis is None:
        return Status(HTTPStatus.NOT_FOUND, ErrorOut(detail="Анализ не найден"))
    payload = AnalysisOut.model_validate(analysis)
    payload.target_name = analysis.target.original_name
    return Status(HTTPStatus.OK, payload)
