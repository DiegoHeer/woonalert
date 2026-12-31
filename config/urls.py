from django.contrib import admin
from django.urls import include, path

import homes.admin  # noqa: F401
import people.admin  # noqa: F401
from config.health import health
from config.login import login

urlpatterns = [
    path("healthz", health, name="health"),
    path("login/", login, name="login"),
    path("accounts/", include("allauth.urls")),
    path("old/", admin.site.urls),
    path("", include("panel.urls")),
]
