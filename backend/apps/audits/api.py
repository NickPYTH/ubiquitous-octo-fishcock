from pathlib import Path

from django.core.files.base import ContentFile
from django.db.models import Count, Q
from ninja import File, Form, Router, Schema
from ninja.errors import HttpError
from ninja.files import UploadedFile

from apps.audits.models import Audit, AuditDocument, Finding, FindingStatus, Requirement
from apps.audits.text_extract import extract_text
from apps.users.auth import RevocableJWTAuth

router = Router(tags=["audits"], auth=RevocableJWTAuth())

MAX_DOCUMENT_BYTES = 20 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".docx"}
GAP_STATUSES = {FindingStatus.PARTIAL, FindingStatus.NON_COMPLIANT, FindingStatus.NOT_FOUND}


def assert_xhr(request) -> None:
    if request.headers.get("X-Requested-With") != "XMLHttpRequest":
        raise HttpError(403, "Запрос отклонён")


def owned_audit(request, audit_id: int) -> Audit:
    audit = Audit.objects.filter(pk=audit_id, owner=request.auth).first()
    if audit is None:
        raise HttpError(404, "Проверка не найдена")
    return audit


class AuditIn(Schema):
    name: str
    description: str = ""


class AuditOut(Schema):
    id: int
    name: str
    description: str
    created_at: str
    owner_username: str
    documents_count: int
    requirements_total: int
    gaps: int

    @staticmethod
    def from_audit(audit) -> "AuditOut":
        owner = getattr(audit, "owner", None)
        return AuditOut(
            id=audit.pk,
            name=audit.name,
            description=audit.description,
            created_at=audit.created_at.isoformat(),
            owner_username=getattr(owner, "username", "") or "",
            documents_count=getattr(audit, "documents_count", 0),
            requirements_total=getattr(audit, "requirements_total", 0),
            gaps=getattr(audit, "gaps", 0),
        )


class DocumentOut(Schema):
    id: int
    title: str
    original_name: str
    url: str
    size: int
    has_text: bool
    uploaded_by: str
    uploaded_at: str

    @staticmethod
    def from_document(document: AuditDocument) -> "DocumentOut":
        author = getattr(document, "uploaded_by", None)
        return DocumentOut(
            id=document.pk,
            title=document.title,
            original_name=document.original_name,
            url=document.file.url if document.file else "",
            size=document.size,
            has_text=bool(document.extracted_text.strip()),
            uploaded_by=getattr(author, "username", "") or "",
            uploaded_at=document.uploaded_at.isoformat(),
        )


class FindingOut(Schema):
    id: int
    code: str
    section: str
    text: str
    status: str
    quote: str
    comment: str

    @staticmethod
    def from_finding(finding: Finding) -> "FindingOut":
        requirement = finding.requirement
        return FindingOut(
            id=finding.pk,
            code=requirement.code,
            section=requirement.section,
            text=requirement.text,
            status=finding.status,
            quote=finding.quote,
            comment=finding.comment,
        )


class FindingIn(Schema):
    status: str
    quote: str = ""
    comment: str = ""


class AuditDetailOut(Schema):
    id: int
    name: str
    description: str
    created_at: str
    documents: list[DocumentOut]
    findings: list[FindingOut]


class RequirementOut(Schema):
    code: str
    section: str
    text: str


class ReportRow(Schema):
    code: str
    section: str
    text: str
    status: str
    quote: str
    comment: str


class ReportOut(Schema):
    total: int
    not_assessed: int
    compliant: int
    partial: int
    non_compliant: int
    not_found: int
    gaps: list[ReportRow]


def annotated_audits(user):
    return Audit.objects.filter(owner=user).select_related("owner").annotate(
        requirements_total=Count("findings", distinct=True),
        gaps=Count("findings", filter=Q(findings__status__in=GAP_STATUSES), distinct=True),
        documents_count=Count("documents", distinct=True),
    )


def open_findings(audit: Audit):
    return audit.findings.select_related("requirement")


@router.get("/audits", response=list[AuditOut])
def list_audits(request):
    return [AuditOut.from_audit(audit) for audit in annotated_audits(request.auth)]


@router.post("/audits", response=AuditOut)
def create_audit(request, payload: AuditIn):
    assert_xhr(request)
    name = payload.name.strip()
    if not name:
        raise HttpError(422, "Введите название информационной системы")
    if len(name) > 200:
        raise HttpError(422, "Название не длиннее 200 символов")
    audit = Audit.objects.create(owner=request.auth, name=name, description=payload.description.strip())
    Finding.objects.bulk_create(
        [
            Finding(audit=audit, requirement=requirement)
            for requirement in Requirement.objects.all()
        ]
    )
    audit.requirements_total = Finding.objects.filter(audit=audit).count()
    audit.gaps = 0
    audit.documents_count = 0
    return AuditOut.from_audit(audit)


@router.get("/audits/{audit_id}", response=AuditDetailOut)
def audit_detail(request, audit_id: int):
    audit = owned_audit(request, audit_id)
    return AuditDetailOut(
        id=audit.pk,
        name=audit.name,
        description=audit.description,
        created_at=audit.created_at.isoformat(),
        documents=[DocumentOut.from_document(item) for item in audit.documents.select_related("uploaded_by")],
        findings=[FindingOut.from_finding(item) for item in open_findings(audit)],
    )


@router.delete("/audits/{audit_id}")
def delete_audit(request, audit_id: int):
    assert_xhr(request)
    audit = owned_audit(request, audit_id)
    for document in audit.documents.all():
        if document.file:
            document.file.delete(save=False)
    audit.delete()
    return {"detail": "ok"}


@router.post("/audits/{audit_id}/documents", response=DocumentOut)
def upload_document(
    request,
    audit_id: int,
    file: UploadedFile = File(...),
    title: str = Form(""),
):
    assert_xhr(request)
    audit = owned_audit(request, audit_id)
    original_name = Path(file.name or "document").name
    extension = Path(original_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HttpError(422, "Нужен файл PDF или DOCX")
    content = file.read()
    if not content:
        raise HttpError(422, "Файл пустой")
    if len(content) > MAX_DOCUMENT_BYTES:
        raise HttpError(422, "Файл больше 20 МБ")
    document_title = title.strip() or Path(original_name).stem
    document = AuditDocument(
        audit=audit,
        title=document_title[:200],
        original_name=original_name[:255],
        size=len(content),
        extracted_text=extract_text(content, extension),
        uploaded_by=request.auth,
    )
    document.file.save(f"{original_name}", ContentFile(content), save=True)
    return DocumentOut.from_document(document)


@router.delete("/audits/{audit_id}/documents/{document_id}")
def delete_document(request, audit_id: int, document_id: int):
    assert_xhr(request)
    audit = owned_audit(request, audit_id)
    document = audit.documents.filter(pk=document_id).first()
    if document is None:
        raise HttpError(404, "Документ не найден")
    if document.file:
        document.file.delete(save=False)
    document.delete()
    return {"detail": "ok"}


@router.patch("/audits/{audit_id}/findings/{finding_id}", response=FindingOut)
def update_finding(request, audit_id: int, finding_id: int, payload: FindingIn):
    assert_xhr(request)
    audit = owned_audit(request, audit_id)
    finding = open_findings(audit).filter(pk=finding_id).first()
    if finding is None:
        raise HttpError(404, "Строка сопоставления не найдена")
    if payload.status not in FindingStatus.values:
        raise HttpError(422, "Неизвестный статус")
    finding.status = payload.status
    finding.quote = payload.quote.strip()
    finding.comment = payload.comment.strip()
    finding.save(update_fields=["status", "quote", "comment"])
    return FindingOut.from_finding(finding)


@router.get("/audits/{audit_id}/report", response=ReportOut)
def audit_report(request, audit_id: int):
    audit = owned_audit(request, audit_id)
    findings = list(open_findings(audit))
    counts = {status: 0 for status in FindingStatus.values}
    gaps = []
    for finding in findings:
        counts[finding.status] = counts.get(finding.status, 0) + 1
        if finding.status in GAP_STATUSES:
            gaps.append(
                ReportRow(
                    code=finding.requirement.code,
                    section=finding.requirement.section,
                    text=finding.requirement.text,
                    status=finding.status,
                    quote=finding.quote,
                    comment=finding.comment,
                )
            )
    return ReportOut(
        total=len(findings),
        not_assessed=counts[FindingStatus.NOT_ASSESSED],
        compliant=counts[FindingStatus.COMPLIANT],
        partial=counts[FindingStatus.PARTIAL],
        non_compliant=counts[FindingStatus.NON_COMPLIANT],
        not_found=counts[FindingStatus.NOT_FOUND],
        gaps=gaps,
    )


@router.get("/requirements", response=list[RequirementOut])
def list_requirements(request, q: str = ""):
    queryset = Requirement.objects.all()
    query = q.strip()
    if query:
        queryset = queryset.filter(Q(code__icontains=query) | Q(text__icontains=query) | Q(section__icontains=query))
    return [RequirementOut(code=item.code, section=item.section, text=item.text) for item in queryset]
