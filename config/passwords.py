"""The password of the admin, for an install without a login server."""

from contextlib import suppress
from typing import Any
from urllib.parse import urlsplit

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.core.cache import cache
from django.utils.crypto import constant_time_compare, salted_hmac

from config.env import env

THIS_COMPUTER = {"localhost", "127.0.0.1"}
WRONG_TRIES = "wrong-tries"
MOST_WRONG_TRIES = 10
SECONDS_TO_WAIT = 5 * 60


class SetupForm(UserCreationForm):
    code = forms.CharField(
        label="Setup code",
        help_text="It is in the logs: docker compose logs woonalert",
        widget=forms.TextInput({"autocomplete": "off"}),
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Name"
        self.fields["username"].help_text = ""
        self.fields["username"].initial = "admin"
        self.fields["password1"].help_text = "At least 10 characters."
        self.fields["password2"].label = "Password again"
        self.fields["password2"].help_text = ""
        if not code_is_needed():
            del self.fields["code"]

    def clean_code(self) -> str:
        if not is_setup_code(self.cleaned_data["code"]):
            raise forms.ValidationError("This is not the setup code.")
        return self.cleaned_data["code"]

    def save_admin(self) -> User:
        self.instance.is_staff = self.instance.is_superuser = True
        return self.save()


def setup_is_open() -> bool:
    return not env.uses_login_server and not _an_admin_has_a_password()


def code_is_needed() -> bool:
    return urlsplit(env.app_url).hostname not in THIS_COMPUTER


def setup_code() -> str:
    """Follows from the secret key, so both web workers know it and nothing is stored."""
    return salted_hmac("woonalert.setup-code", "", algorithm="sha256").hexdigest()[:12]


def is_setup_code(text: str) -> bool:
    return constant_time_compare(text.strip(), setup_code())


def too_many_tries() -> bool:
    return cache.get(WRONG_TRIES, 0) >= MOST_WRONG_TRIES


def count_wrong_try() -> None:
    """For all visitors together: behind an unknown proxy, the address of a visitor can be false."""
    if not cache.add(WRONG_TRIES, 1, SECONDS_TO_WAIT):
        with suppress(ValueError):  # the count ended just now
            cache.incr(WRONG_TRIES)


def _an_admin_has_a_password() -> bool:
    return any(admin.has_usable_password() for admin in User.objects.filter(is_staff=True, is_active=True))
