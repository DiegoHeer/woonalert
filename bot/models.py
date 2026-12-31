from django.db import models


class SavedBot(models.Model):
    """The Telegram bot from the panel. There is one row at most."""

    token = models.CharField(max_length=200)
    name = models.CharField(max_length=64)
    refused = models.BooleanField(default=False)

    def __str__(self) -> str:
        return f"@{self.name}"
