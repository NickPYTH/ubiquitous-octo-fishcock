import mimetypes

from django.core.files.storage import default_storage
from django.http import FileResponse, Http404


def serve_media(request, path: str):
    parts = [part for part in str(path).split("/") if part]
    if not parts or any(part in {".", ".."} for part in parts):
        raise Http404
    key = "/".join(parts)
    if not default_storage.exists(key):
        raise Http404
    content_type = mimetypes.guess_type(key)[0] or "application/octet-stream"
    response = FileResponse(default_storage.open(key, "rb"), content_type=content_type)
    response["Cache-Control"] = "public, max-age=86400"
    return response
