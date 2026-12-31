from collections.abc import Callable
from typing import Any

from django.contrib.auth.views import redirect_to_login
from django.http import HttpRequest, HttpResponse

OPEN = {
    "health",
    "login",
    "setup",
    "log_out",
    "logged_out",
    "openid_connect_login",
    "openid_connect_callback",
    "socialaccount_login_cancelled",
    "socialaccount_login_error",
}


class AdminOnlyMiddleware:
    """Closes every page that is not in OPEN, so a new page cannot be forgotten."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        return self.get_response(request)

    def process_view(self, request: HttpRequest, *_view: Any) -> HttpResponse | None:
        if request.user.is_staff or request.resolver_match.view_name in OPEN:
            return None
        return redirect_to_login(request.get_full_path())
