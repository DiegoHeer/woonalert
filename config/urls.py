from django.contrib import admin
from django.urls import include, path

from config.health import health
from config.login import login

urlpatterns = [
    path("healthz", health),
    path("login/", login),
    path("accounts/", include("allauth.urls")),
    path("", admin.site.urls),
]
