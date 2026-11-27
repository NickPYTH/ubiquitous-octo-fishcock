from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    telegram_id = models.BigIntegerField("Telegram ID", null=True, blank=True, unique=True)
    telegram_username = models.CharField("Telegram username", max_length=32, blank=True, default="")

    class Meta:
        verbose_name = "пользователь"
        verbose_name_plural = "пользователи"
