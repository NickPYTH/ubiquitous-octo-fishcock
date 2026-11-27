from django.conf import settings
from storages.backends.s3 import S3Storage


class MediaStorage(S3Storage):
    """Все загружаемые файлы. Статика Django сюда не попадает."""

    def url(self, name, parameters=None, expire=None, http_method=None):
        clean = str(name).lstrip("/")
        base = settings.MEDIA_URL
        if not base.endswith("/"):
            base = f"{base}/"
        return f"{base}{clean}"
