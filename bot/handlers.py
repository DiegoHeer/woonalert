from collections.abc import Callable, Coroutine
from contextlib import suppress
from typing import Any

from asgiref.sync import sync_to_async
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import override
from loguru import logger
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions, Message, Update
from telegram.constants import ParseMode
from telegram.error import BadRequest
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

from bot import places
from bot.jobs import in_background
from bot.render import home_buttons, list_messages
from bot.screen import Screen
from bot.setup import answer, ask, finish_places, finish_towns, settings_screen, toggle_site, toggle_town
from homes.checking import save_and_judge
from homes.models import Match
from people.models import Person

PRIVATE = Screen("This bot is private. You need an invite link. / Deze bot is privé. Je hebt een uitnodiging nodig.")

Threads = Callable[[Callable[..., Any]], Callable[..., Any]]
Handler = Callable[[Update, ContextTypes.DEFAULT_TYPE], Coroutine[Any, Any, None]]


def add_handlers(app: Application) -> None:
    private = filters.ChatType.PRIVATE
    for command, action in COMMANDS.items():
        app.add_handler(CommandHandler(command, _on_message(action), filters=private))
    app.add_handler(MessageHandler(private & filters.TEXT, _on_text))
    location = private & filters.LOCATION & filters.UpdateType.MESSAGE  # a live location sends an edit at each move
    app.add_handler(MessageHandler(location, _on_message(_located)))
    app.add_handler(CallbackQueryHandler(_on_tap(in_background), pattern="^place_pick:", block=False))
    app.add_handler(CallbackQueryHandler(_on_tap(sync_to_async)))
    app.add_error_handler(_log_error)


def _start(person: Person, _message: Message) -> list[Screen]:
    if not person.active:
        return [_resume(person)]
    return [settings_screen(person)]


def _settings(person: Person, _message: Message) -> list[Screen]:
    return [settings_screen(person)]


def _today(person: Person, _message: Message) -> list[Screen]:
    midnight = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    matches = person.matches.filter(sent_at__gte=midnight).select_related("home")
    if not matches:
        return [Screen(_("No homes for you today. I keep looking."))]
    return [Screen(text) for text, _shown in list_messages(matches, _("Homes of today"))]


def _pause(person: Person, _message: Message) -> list[Screen]:
    Person.objects.filter(pk=person.pk).update(active=False)
    button = InlineKeyboardButton(_("Start again"), callback_data="resume")
    return [Screen(_("Paused. I send you nothing until you start again."), InlineKeyboardMarkup([[button]]))]


def _help(_person: Person, _message: Message) -> list[Screen]:
    return [
        Screen(
            _(
                "I send you a message when a home fits you. I never apply for you: you do that on the site.\n\n"
                "/settings – see or change what you look for\n"
                "/today – the homes of today again\n"
                "/pause – stop the messages for a while\n"
                "/delete – erase your data"
            )
        )
    ]


def _delete(_person: Person, _message: Message) -> list[Screen]:
    buttons = [
        InlineKeyboardButton(_("Yes, erase everything"), callback_data="delete:yes"),
        InlineKeyboardButton(_("No"), callback_data="delete:no"),
    ]
    return [Screen(_("Do you want to erase all your data? You need a new invite to come back."), _column(buttons))]


def _typed(person: Person, message: Message) -> list[Screen]:
    if places.is_asking(person):
        return [places.typed(person, message.text)]
    return [answer(person, person.asking, message.text)] if person.asking else _help(person, message)


def _located(person: Person, message: Message) -> list[Screen]:
    if not places.is_asking(person):
        return _help(person, message)
    name = message.venue.title if message.venue else ""
    return [places.save_location(person, message.location.latitude, message.location.longitude, name)]


def _confirm_delete(person: Person, choice: str) -> Screen:
    if choice != "yes":
        return settings_screen(person)
    person.delete()
    return Screen(_("Your data is erased. Goodbye!"))


def _resume(person: Person) -> Screen:
    save_and_judge(person, active=True)
    return settings_screen(person)


def _answer_home(person: Person, match_id: str, choice: str) -> Screen:
    match = person.matches.filter(pk=match_id).select_related("home").first()
    if not match or choice not in Match.Answer.values:
        return Screen(alert=_("This home is gone."))
    match.answer = choice
    match.save(update_fields=["answer"])
    return Screen(keyboard=home_buttons(match))


def _ask(person: Person, field: str) -> Screen:
    return ask(person, field) if person.setup_done else settings_screen(person)


COMMANDS = {
    "start": _start,
    "settings": _settings,
    "today": _today,
    "pause": _pause,
    "help": _help,
    "delete": _delete,
}
TAPS: dict[str, Callable[..., Screen]] = {
    "set": answer,
    "ask": _ask,
    "town": toggle_town,
    "towns": toggle_site,
    "towns_done": finish_towns,
    "places": places.list_places,
    "place_new": places.ask_address,
    "place_pick": places.pick_address,
    "place": places.show_place,
    "place_far": places.ask_limit,
    "place_limit": places.set_limit,
    "place_remove": places.remove_place,
    "places_done": finish_places,
    "resume": _resume,
    "delete": _confirm_delete,
    "answer": _answer_home,
}


def _on_message(action: Callable[[Person, Message], list[Screen]], in_thread: Threads = sync_to_async) -> Handler:
    def screens(chat_id: int, message: Message) -> list[Screen]:
        person = _find(chat_id) or _join(chat_id, message.text or "")
        if not person:
            return [PRIVATE]
        with override(person.language):
            return action(person, message)

    async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        for screen in await in_thread(screens)(update.effective_chat.id, update.effective_message):
            await context.bot.send_message(
                update.effective_chat.id,
                screen.text,
                reply_markup=screen.keyboard,
                parse_mode=ParseMode.HTML,
                link_preview_options=LinkPreviewOptions(is_disabled=True),
            )

    return handle


async def _on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """An address search can be slow, so only the person who asked waits for it."""
    if await sync_to_async(_wants_search)(update.effective_chat.id):
        context.application.create_task(_on_message(_typed, in_background)(update, context), update)
    else:
        await _on_message(_typed)(update, context)


def _wants_search(chat_id: int) -> bool:
    person = _find(chat_id)
    return person is not None and places.is_asking_address(person)


def _on_tap(in_thread: Threads) -> Handler:
    async def handle(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        screen = await in_thread(_tapped)(update.effective_chat.id, query.data)
        with suppress(BadRequest):  # Telegram refuses a late answer, but the tap still counts
            await query.answer(screen.alert, show_alert=bool(screen.alert))
        if screen.alert:
            return
        try:
            if screen.text:
                await query.edit_message_text(screen.text, reply_markup=screen.keyboard, parse_mode=ParseMode.HTML)
            else:
                await query.edit_message_reply_markup(screen.keyboard)
        except BadRequest as error:
            if "not modified" not in str(error):
                raise

    return handle


def _tapped(chat_id: int, data: str) -> Screen:
    person = _find(chat_id)
    if not person:
        return PRIVATE
    name, *values = data.split(":", 2)
    with override(person.language):
        return TAPS[name](person, *values) if name in TAPS else settings_screen(person)


def _find(chat_id: int) -> Person | None:
    return Person.objects.filter(chat_id=chat_id).first()


def _join(chat_id: int, text: str) -> Person | None:
    command, _space, token = text.partition(" ")
    if command != "/start" or not token:
        return None
    Person.objects.filter(invite_token=token).update(chat_id=chat_id, invite_token=None)
    return _find(chat_id)


def _column(buttons: list[InlineKeyboardButton]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[button] for button in buttons])


async def _log_error(_update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.opt(exception=context.error).error("Bot error")
