from django.urls import include, path

from config.health import health
from config.login import login

urlpatterns = [
    path("healthz", health, name="health"),
    path("login/", login, name="login"),
    path("accounts/", include("allauth.urls")),
    path("", include("panel.urls")),
]
