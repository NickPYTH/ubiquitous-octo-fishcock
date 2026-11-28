from django.conf import settings
from ninja import NinjaAPI

from apps.audits.api import router as audits_router
from apps.rag.api import router as rag_router
from apps.users.api import router as auth_router

api = NinjaAPI(
    title="Hakaton API",
    urls_namespace="api",
    docs_url="/docs" if settings.DEBUG else None,
)


@api.get("/health", auth=None, tags=["service"])
def health(request):
    return {"status": "ok"}


api.add_router("/auth", auth_router)
api.add_router("", audits_router)
api.add_router("/rag", rag_router)
