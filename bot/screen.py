from dataclasses import dataclass

from telegram import InlineKeyboardButton, InlineKeyboardMarkup


@dataclass(frozen=True)
class Screen:
    text: str | None = None
    keyboard: InlineKeyboardMarkup | None = None
    alert: str | None = None


def rows(buttons: list[InlineKeyboardButton], width: int) -> list[list[InlineKeyboardButton]]:
    return [buttons[start : start + width] for start in range(0, len(buttons), width)]


def lines(*texts: str) -> str:
    return "\n\n".join(text for text in texts if text)
