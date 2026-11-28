import uuid
from pathlib import Path

from django.conf import settings
from django.db import models


def document_upload_to(instance, filename: str) -> str:
    extension = Path(filename).suffix.lower()
    return f"audits/{instance.audit_id}/{uuid.uuid4().hex}{extension}"


class Requirement(models.Model):
    code = models.CharField("код", max_length=64, unique=True)
    section = models.CharField("раздел", max_length=120)
    text = models.TextField("требование")
    sort_order = models.PositiveIntegerField("порядок", default=0)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "требование"
        verbose_name_plural = "требования"

    def __str__(self) -> str:
        return self.code


class Audit(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="audits",
        verbose_name="владелец",
    )
    name = models.CharField("информационная система", max_length=200)
    description = models.TextField("описание", blank=True, default="")
    created_at = models.DateTimeField("создана", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "проверка"
        verbose_name_plural = "проверки"

    def __str__(self) -> str:
        return self.name


class AuditDocument(models.Model):
    audit = models.ForeignKey(Audit, on_delete=models.CASCADE, related_name="documents", verbose_name="проверка")
    title = models.CharField("название", max_length=200)
    original_name = models.CharField("имя файла", max_length=255)
    file = models.FileField("файл", upload_to=document_upload_to)
    extracted_text = models.TextField("извлечённый текст", blank=True, default="")
    size = models.PositiveIntegerField("размер", default=0)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="uploaded_audit_documents",
        verbose_name="загрузил",
    )
    uploaded_at = models.DateTimeField("загружен", auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]
        verbose_name = "документ проверки"
        verbose_name_plural = "документы проверки"

    def __str__(self) -> str:
        return self.title


class FindingStatus(models.TextChoices):
    NOT_ASSESSED = "not_assessed", "Не оценено"
    COMPLIANT = "compliant", "Соответствует"
    PARTIAL = "partial", "Частично"
    NON_COMPLIANT = "non_compliant", "Не соответствует"
    NOT_FOUND = "not_found", "Не найдено"


class Finding(models.Model):
    audit = models.ForeignKey(Audit, on_delete=models.CASCADE, related_name="findings", verbose_name="проверка")
    requirement = models.ForeignKey(Requirement, on_delete=models.CASCADE, related_name="findings", verbose_name="требование")
    status = models.CharField(
        "статус",
        max_length=20,
        choices=FindingStatus.choices,
        default=FindingStatus.NOT_ASSESSED,
    )
    quote = models.TextField("цитата", blank=True, default="")
    comment = models.TextField("комментарий", blank=True, default="")

    class Meta:
        ordering = ["requirement__sort_order", "id"]
        constraints = [
            models.UniqueConstraint(fields=["audit", "requirement"], name="unique_finding_per_requirement"),
        ]
        verbose_name = "сопоставление"
        verbose_name_plural = "сопоставления"

    def __str__(self) -> str:
        return f"{self.audit_id}:{self.requirement_id}"
