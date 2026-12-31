from django.urls import path

from panel import homes, people, telegram, views

urlpatterns = [
    path("", views.today, name="today"),
    path("check/<str:code>/", views.check_now, name="check_now"),
    path("people/", people.people, name="people"),
    path("people/new/", people.new_person, name="new_person"),
    path("people/<int:pk>/", people.person, name="person"),
    path("people/<int:pk>/active/", people.set_active, name="set_active"),
    path("people/<int:pk>/invite/", people.invite, name="invite"),
    path("people/<int:pk>/delete/", people.delete_person, name="delete_person"),
    path("people/<int:pk>/places/<int:place_pk>/delete/", people.delete_place, name="delete_place"),
    path("homes/", homes.homes, name="homes"),
    path("telegram/", telegram.telegram, name="telegram"),
    path("logout/", views.log_out, name="log_out"),
    path("logged-out/", views.logged_out, name="logged_out"),
]
