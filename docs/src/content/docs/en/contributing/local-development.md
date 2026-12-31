---
title: Local development
sidebar:
  order: 1
---

Woonalert takes no code pull requests yet. This page is for people who want to change their own copy. See
[CONTRIBUTING.md](https://github.com/DiegoHeer/woonalert/blob/main/CONTRIBUTING.md) for bugs and ideas.

You need [uv](https://docs.astral.sh/uv/), GNU gettext, and Docker for `make verify`.

1. Make a second [Telegram bot](../getting-started/telegram-bot.md) for tests. Put its name and token in `.env`:

   ```bash
   TELEGRAM_BOT_NAME=my_test_bot
   TELEGRAM_BOT_TOKEN='the token of the test bot'
   ```

2. Start the panel and the bot:

   ```bash
   uv sync
   make dev
   ```

3. Without a login server, make a login with a password. It only works in development:

   ```bash
   DEBUG=true uv run python manage.py createsuperuser
   ```

4. Open `http://localhost:8000`.

## Commands

| Command | What it does |
|---|---|
| `make test` | The unit tests |
| `make lint` | The style checks |
| `make fmt` | Fix the style |
| `make texts` | Collect new texts for the Dutch translation in `locale/nl` |
| `make verify` | Build the image and test the running container, with stand-ins for Telegram and the housing sites |

## This website

It is in `docs/`, and needs Node 24 and pnpm:

```bash
cd docs
pnpm install
pnpm dev
```

The Dutch pages are in `src/content/docs/`, the English ones in `src/content/docs/en/`. Each page exists in both languages.

The clips of the admin panel are films of the real panel, with made-up people and homes. After a change of the panel or the
story animation, make them again. You need `img2webp` and `cwebp`, from the package `webp`:

```bash
make clips
```
