from django.contrib import admin

from apps.rag.models import Analysis, AnalysisMessage, Chunk, Document


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("id", "kind", "original_name", "status", "pages_done", "pages_total", "chunk_count", "created_at")
    list_filter = ("kind", "status")
    search_fields = ("original_name", "title", "content_hash")


@admin.register(Chunk)
class ChunkAdmin(admin.ModelAdmin):
    list_display = ("id", "document", "ordinal", "section_path")
    list_filter = ("document__kind",)
    search_fields = ("text", "section_path")


@admin.register(Analysis)
class AnalysisAdmin(admin.ModelAdmin):
    list_display = ("id", "status", "target", "reference", "created_at")
    list_filter = ("status",)


@admin.register(AnalysisMessage)
class AnalysisMessageAdmin(admin.ModelAdmin):
    list_display = ("id", "analysis", "role", "created_at")
    list_filter = ("role",)
