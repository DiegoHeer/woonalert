from django.urls import path
from django.views.generic import RedirectView

from panel import views

urlpatterns = [
    path("", views.today, name="today"),
    path("check/<str:code>/", views.check_now, name="check_now"),
    path("people/", RedirectView.as_view(url="/old/people/person/"), name="people"),
    path("homes/", RedirectView.as_view(url="/old/homes/match/"), name="homes"),
    path("logout/", views.log_out, name="log_out"),
    path("logged-out/", views.logged_out, name="logged_out"),
]
