from django.contrib import admin

from apps.audits.models import Audit, AuditDocument, Finding, Requirement


@admin.register(Requirement)
class RequirementAdmin(admin.ModelAdmin):
    list_display = ("sort_order", "code", "section")
    search_fields = ("code", "text", "section")


class DocumentInline(admin.TabularInline):
    model = AuditDocument
    extra = 0


@admin.register(Audit)
class AuditAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "created_at")
    search_fields = ("name", "owner__username")
    inlines = [DocumentInline]


@admin.register(Finding)
class FindingAdmin(admin.ModelAdmin):
    list_display = ("audit", "requirement", "status")
    list_filter = ("status", "requirement__section")
