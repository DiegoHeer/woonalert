from django.contrib import admin
from django.urls import include, path

import homes.admin  # noqa: F401
import people.admin  # noqa: F401
from config.health import health
from config.login import login
from homes.dashboard import check_now

admin.site.index_title = "Overview"

urlpatterns = [
    path("healthz", health),
    path("login/", login),
    path("accounts/", include("allauth.urls")),
    path("check/<str:code>/", admin.site.admin_view(check_now), name="check_now"),
    path("", admin.site.urls),
]
