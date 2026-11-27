from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from apps.users.models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ("username", "email", "telegram_id", "telegram_username", "is_staff", "is_active")
    search_fields = ("username", "email", "telegram_username")
    fieldsets = (
        *DjangoUserAdmin.fieldsets,
        ("Профиль", {"fields": ("avatar", "telegram_id", "telegram_username")}),
    )
