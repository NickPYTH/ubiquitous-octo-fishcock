import uuid
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from PIL import Image, UnidentifiedImageError

MAX_AVATAR_BYTES = 2 * 1024 * 1024
IMAGE_FORMATS = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp",
    "GIF": ".gif",
}


class AvatarError(Exception):
    pass


def save_avatar(user, uploaded) -> None:
    data = uploaded.read(MAX_AVATAR_BYTES + 1)
    if not data:
        raise AvatarError("Файл пустой")
    if len(data) > MAX_AVATAR_BYTES:
        raise AvatarError("Файл больше 2 МБ")
    extension = _image_extension(data)
    previous = user.avatar.name
    user.avatar.save(f"{uuid.uuid4().hex}{extension}", ContentFile(data), save=True)
    if previous and previous != user.avatar.name:
        default_storage.delete(previous)


def clear_avatar(user) -> None:
    if user.avatar:
        user.avatar.delete(save=True)


def _image_extension(data: bytes) -> str:
    try:
        image = Image.open(BytesIO(data))
        image.verify()
        confirmed = Image.open(BytesIO(data))
        extension = IMAGE_FORMATS.get(confirmed.format or "")
    except (UnidentifiedImageError, OSError) as exc:
        raise AvatarError("Нужен файл JPEG, PNG, WEBP или GIF") from exc
    if not extension:
        raise AvatarError("Нужен файл JPEG, PNG, WEBP или GIF")
    return extension
