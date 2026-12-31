# CLAUDE.md: woonalert

A Telegram bot that sends rental homes that fit, with an admin panel. One container, one SQLite file.
[README.md](README.md) says what it is, and `docs/` how to run and develop it. This file holds only what the code does not show.

## Layout

```
sites/    one reader per housing site; registry.py lists them
homes/    checks, stored homes, the rules that say if a home fits
people/   the people and their settings
bot/      the chat: setup questions, alerts, planned jobs
panel/    the admin pages, with their own CSS and no framework
config/   settings (env.py lists them all), login, logs, health
locale/   Dutch texts; the English texts are in the code
docs/     the website: guides and drawn animations
clips/    films the panel and the story for the website and the README
```

## Commands

`make dev`, `make test`, `make lint`, `make fmt`, `make texts`, `make verify`, `make clips`. See `docs/src/content/docs/en/contributing/local-development.md`.

## Traps

1. `provider_id` stays `pocket-id` for every login server. It is in the callback address, so a change breaks the
   login of each install.
2. The bot and the web server are two processes on one SQLite file. Change what a person
   wants (towns, rent, household, places) only through `save_and_judge` or `judging_after`, else the bot can send a home that fitted only the
   old settings.
3. A value that a site does not give is `None`, never a guess. For the town, rent and bedrooms, and for the position
   when a place has a limit, the person then gets a warning to check it.
4. Telegram addresses contain the bot token. Keep `httpx` logs at WARNING, and `diagnose=False` in the logger:
   a traceback could show an income.
5. After a change of a text, run `make texts` and translate it in `locale/nl`. The `.mo` files are not in git.
6. The panel is in English only. The chat is in English and Dutch.
7. In the panel, yellow means one thing: a home was sent.
8. Tests never touch the real housing sites or Telegram. `tests/e2e/` has stand-ins for both, and for the login.
9. `OIDC_SERVER_URL` or `OIDC_CLIENT_ID` alone turns the password login off. Keep it so: else a typing error in the login
   server settings opens the password setup.

## Conventions

- Conventional Commits, atomic. PRs merge with merge commits only, at about 600 changed lines or fewer.
- Specs and plans go in `.superpowers/`, which git ignores.
