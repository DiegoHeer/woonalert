from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.socialaccount.models import SocialLogin
from django.conf import settings
from django.contrib.auth.views import LoginView
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode

from config.env import env


class AdminOnlyAdapter(DefaultSocialAccountAdapter):
    def pre_social_login(self, request: HttpRequest, sociallogin: SocialLogin) -> None:
        user, allowed = sociallogin.user, _is_admin(sociallogin)
        user.is_staff = user.is_superuser = allowed
        if user.pk:
            user.save(update_fields=["is_staff", "is_superuser"])
        if not allowed:
            raise ImmediateHttpResponse(render(request, "panel/refused.html", status=403))


def login(request: HttpRequest) -> HttpResponse:
    if not env.oidc_client_id:
        if settings.DEBUG:
            return LoginView.as_view(template_name="panel/login.html")(request)
        raise ImproperlyConfigured("Set OIDC_CLIENT_ID")
    pocket_id = reverse("openid_connect_login", args=[settings.POCKET_ID])
    return redirect(f"{pocket_id}?{urlencode({'next': request.GET.get('next', '/')})}")


def _is_admin(sociallogin: SocialLogin) -> bool:
    admins = {email.strip().lower() for email in env.admin_emails.split(",") if email.strip()}
    return any(address.verified and address.email.lower() in admins for address in sociallogin.email_addresses)
