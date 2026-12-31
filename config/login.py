from typing import Any

from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.socialaccount.models import SocialLogin
from django.conf import settings
from django.contrib.auth import login as start_session
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode

from config.env import env
from config.passwords import SetupForm, count_wrong_try, setup_is_open, too_many_tries


class AdminOnlyAdapter(DefaultSocialAccountAdapter):
    def pre_social_login(self, request: HttpRequest, sociallogin: SocialLogin) -> None:
        user, allowed = sociallogin.user, _is_admin(sociallogin)
        user.is_staff = user.is_superuser = allowed
        if user.pk:
            user.save(update_fields=["is_staff", "is_superuser"])
        if not allowed:
            raise ImmediateHttpResponse(render(request, "panel/refused.html", status=403))


class PasswordLogin(LoginView):
    template_name = "panel/login.html"

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if too_many_tries():
            return _wait(request, self.template_name)
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form: AuthenticationForm) -> HttpResponse:
        count_wrong_try()
        return super().form_invalid(form)


def login(request: HttpRequest) -> HttpResponse:
    if env.uses_login_server:
        return _to_login_server(request)
    if setup_is_open():
        return redirect("setup")
    return PasswordLogin.as_view()(request)


def setup(request: HttpRequest) -> HttpResponse:
    if not setup_is_open():
        return redirect("login")
    if request.method == "POST" and too_many_tries():
        return _wait(request, "panel/setup.html")
    form = SetupForm(request.POST or None)
    if form.is_valid():
        return _make_first_admin(request, form)
    if "code" in form.errors:
        count_wrong_try()
    return render(request, "panel/setup.html", {"form": form})


def _make_first_admin(request: HttpRequest, form: SetupForm) -> HttpResponse:
    with transaction.atomic():
        if not setup_is_open():  # another visitor was faster
            return redirect("login")
        admin = form.save_admin()
    start_session(request, admin)
    return redirect("today")


def _wait(request: HttpRequest, page: str) -> HttpResponse:
    return render(request, page, {"too_many_tries": True}, status=429)


def _to_login_server(request: HttpRequest) -> HttpResponse:
    for name in ("oidc_server_url", "oidc_client_id"):
        if not getattr(env, name):
            raise ImproperlyConfigured(f"Set {name.upper()}")
    pocket_id = reverse("openid_connect_login", args=[settings.POCKET_ID])
    return redirect(f"{pocket_id}?{urlencode({'next': request.GET.get('next', '/')})}")


def _is_admin(sociallogin: SocialLogin) -> bool:
    admins = {email.strip().lower() for email in env.admin_emails.split(",") if email.strip()}
    return any(address.verified and address.email.lower() in admins for address in sociallogin.email_addresses)
