from django.contrib import admin
from django.urls import path

from config.api import api

admin.site.site_header = "Панель управления"
admin.site.site_title = "Панель управления"
admin.site.index_title = "Сервис"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", api.urls),
]
