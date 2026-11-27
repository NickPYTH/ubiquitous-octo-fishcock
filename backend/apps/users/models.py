from django.contrib.auth.models import AbstractUser
from django.db import models


def avatar_upload_to(instance, filename: str) -> str:
    return f"avatars/{instance.pk}/{filename}"


class User(AbstractUser):
    telegram_id = models.BigIntegerField("Telegram ID", null=True, blank=True, unique=True)
    telegram_username = models.CharField("Telegram username", max_length=32, blank=True, default="")
    avatar = models.ImageField("аватар", upload_to=avatar_upload_to, blank=True)

    class Meta:
        verbose_name = "пользователь"
        verbose_name_plural = "пользователи"
