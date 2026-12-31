from bisect import bisect_right

from django import template

from bot.render import facts
from config.env import env
from panel import words

HEAT_FROM = [1, 3, 6, 10]  # the legend in today.html says the same

register = template.Library()

register.filter("facts", facts)
register.filter("sent_to", words.sent_to)
register.filter("answers", words.answers)
register.filter("not_sent", words.not_sent)
register.filter("reasons", words.reasons)
register.filter("warnings", words.warnings)
register.filter("why_not", words.why_not)
register.filter("state", words.state)
register.filter("looks_for", words.looks_for)
register.filter("places", words.places)
register.filter("place_kinds", words.place_kinds)
register.filter("distances", words.distances)
register.filter("site_name", words.site_name)
register.filter("short_site_name", words.short_site_name)
register.filter("total", lambda counts: sum(counts))


@register.simple_tag
def bot_is_in_settings() -> bool:
    return bool(env.telegram_bot_token)


@register.filter
def heat(count: int) -> int:
    """How strong the color of this number is, from 0 to 4."""
    return bisect_right(HEAT_FROM, count)


@register.filter
def pairs(first: list, second: list) -> list[tuple]:
    return list(zip(first, second, strict=True))
