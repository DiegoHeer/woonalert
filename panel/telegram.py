"""The page where the admin connects the Telegram bot."""

from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render

from bot.account import account
from bot.connect import TokenRefused, connect
from panel.forms import TokenForm


def telegram(request: HttpRequest) -> HttpResponse:
    bot = account()
    if bot and bot.from_settings:
        return render(request, "panel/telegram.html", {"page": "telegram", "bot": bot})
    form = TokenForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            name = connect(form.cleaned_data["token"])
        except TokenRefused as error:
            form.add_error("token", str(error))
        else:
            messages.success(request, f"Connected to @{name}. The bot starts in a few seconds.")
            return redirect("today")
    return render(request, "panel/telegram.html", {"page": "telegram", "bot": bot, "form": form})
