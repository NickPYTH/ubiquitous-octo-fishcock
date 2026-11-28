import django.db.models.deletion
import apps.audits.models
from django.conf import settings
from django.db import migrations, models


def seed_requirements(apps, schema_editor):
    from apps.audits.seed import seed_requirements as seed

    seed(apps.get_model("audits", "Requirement"))


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("users", "0003_remove_telegram"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Requirement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.CharField(max_length=64, unique=True, verbose_name="код")),
                ("section", models.CharField(max_length=120, verbose_name="раздел")),
                ("text", models.TextField(verbose_name="требование")),
                ("sort_order", models.PositiveIntegerField(default=0, verbose_name="порядок")),
            ],
            options={
                "verbose_name": "требование",
                "verbose_name_plural": "требования",
                "ordering": ["sort_order", "id"],
            },
        ),
        migrations.CreateModel(
            name="Audit",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=200, verbose_name="информационная система")),
                ("description", models.TextField(blank=True, default="", verbose_name="описание")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="создана")),
                (
                    "owner",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="audits",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="владелец",
                    ),
                ),
            ],
            options={
                "verbose_name": "проверка",
                "verbose_name_plural": "проверки",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="AuditDocument",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=200, verbose_name="название")),
                ("original_name", models.CharField(max_length=255, verbose_name="имя файла")),
                ("file", models.FileField(upload_to=apps.audits.models.document_upload_to, verbose_name="файл")),
                ("extracted_text", models.TextField(blank=True, default="", verbose_name="извлечённый текст")),
                ("size", models.PositiveIntegerField(default=0, verbose_name="размер")),
                ("uploaded_at", models.DateTimeField(auto_now_add=True, verbose_name="загружен")),
                (
                    "audit",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="documents",
                        to="audits.audit",
                        verbose_name="проверка",
                    ),
                ),
            ],
            options={
                "verbose_name": "документ проверки",
                "verbose_name_plural": "документы проверки",
                "ordering": ["-uploaded_at"],
            },
        ),
        migrations.CreateModel(
            name="Finding",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("not_assessed", "Не оценено"),
                            ("compliant", "Соответствует"),
                            ("partial", "Частично"),
                            ("non_compliant", "Не соответствует"),
                            ("not_found", "Не найдено"),
                        ],
                        default="not_assessed",
                        max_length=20,
                        verbose_name="статус",
                    ),
                ),
                ("quote", models.TextField(blank=True, default="", verbose_name="цитата")),
                ("comment", models.TextField(blank=True, default="", verbose_name="комментарий")),
                (
                    "audit",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="findings",
                        to="audits.audit",
                        verbose_name="проверка",
                    ),
                ),
                (
                    "requirement",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="findings",
                        to="audits.requirement",
                        verbose_name="требование",
                    ),
                ),
            ],
            options={
                "verbose_name": "сопоставление",
                "verbose_name_plural": "сопоставления",
                "ordering": ["requirement__sort_order", "id"],
            },
        ),
        migrations.AddConstraint(
            model_name="finding",
            constraint=models.UniqueConstraint(fields=("audit", "requirement"), name="unique_finding_per_requirement"),
        ),
        migrations.RunPython(seed_requirements, migrations.RunPython.noop),
    ]
